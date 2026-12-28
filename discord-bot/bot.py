"""Library-only Discord slash commands, no message-content or member access."""
import asyncio
import logging
import os
from pathlib import Path
import time
from urllib.parse import quote

import discord
from discord import app_commands
from search import SITE, TextIndex, catalogue_search, edition_map, public_json, query_terms

LOG = logging.getLogger("bcl")
ALLOWED = discord.AllowedMentions.none()
ARCHIVE = Path(os.getenv("BCL_ARCHIVE_DIR","/srv/bcl-archive"))
INDEX = Path(os.getenv("BCL_SEARCH_DB","/var/lib/bcl-bot/text.sqlite3"))

def plain(value, n):
    # Discord user-derived text is displayed, not interpreted as mentions or formatting.
    value = " ".join(str(value or "").split())
    return discord.utils.escape_mentions(discord.utils.escape_markdown(value[:n]))

class LibraryBot(discord.Client):
    def __init__(self,guild):
        super().__init__(intents=discord.Intents.none(),allowed_mentions=ALLOWED)
        self.guild=guild
        self.tree=app_commands.CommandTree(self)
        self.index=TextIndex(INDEX,ARCHIVE)
        self.editions={}
        self.edition_time=0
        self.catalogue=[]
        self.catalogue_time=0
        self.catalogue_lock=asyncio.Lock()
        self.edition_lock=asyncio.Lock()
        self.index_task=None
        self.text_count=0
        self.work=asyncio.Semaphore(4)

    async def public_catalogue(self):
        async with self.catalogue_lock:
            if time.monotonic()-self.catalogue_time>=300 or not self.catalogue:
                result=await asyncio.to_thread(public_json,"/catalog.json")
                if not isinstance(result,list):raise ValueError("Unexpected catalogue")
                self.catalogue=result
                self.catalogue_time=time.monotonic()
            return self.catalogue

    async def public_editions(self, force=False):
        async with self.edition_lock:
            if force or time.monotonic()-self.edition_time>=300 or not self.edition_time:
                try:
                    self.editions=edition_map(await asyncio.to_thread(public_json,"/api/reading-room"))
                    self.edition_time=time.monotonic()
                except Exception:
                    self.editions={}
                    self.edition_time=0
                    raise
            return self.editions.copy()

    async def refresh_index(self):
        while True:
            try:
                editions=await self.public_editions(force=True)
                count,fail=await asyncio.to_thread(self.index.refresh,editions)
                self.text_count=count
                LOG.info("Text index refresh: %d searchable editions; %d unavailable/extraction failures",count,fail)
            except Exception:
                # No exception details, tokens, queries, or URLs in logs.
                LOG.warning("Text index refresh temporarily unavailable")
            await asyncio.sleep(600)

    async def setup_hook(self):
        self.tree.add_command(group,guild=self.guild)
        await self.tree.sync(guild=self.guild)
        self.index_task=asyncio.create_task(self.refresh_index())
        LOG.info("Library commands registered")

    async def close(self):
        if self.index_task:
            self.index_task.cancel()
        await super().close()

group=app_commands.Group(name="library",description="Search Benedict's Catholic Library")

@group.command(name="help",description="How to search the public library")
async def help_cmd(interaction:discord.Interaction):
    await interaction.response.send_message(
        "**Benedict’s Catholic Library**\n"
        "/library catalogue query: search titles, authors and topics. Known topic names use exact filtering.\n"
        "/library text query: find actual words in verified hosted public-domain editions. Results include edition and page/chunk.\n"
        "Only hosted text layers are searched; scanned PDFs without text will not match. Results are private to you.\n"
        +SITE, ephemeral=True,allowed_mentions=ALLOWED)

async def bad_query(i,q):
    try:query_terms(q)
    except ValueError as e:
        await i.response.send_message(str(e), ephemeral=True,allowed_mentions=ALLOWED)
        return True
    return False

@group.command(name="catalogue",description="Search public catalogue by title, author or exact topic")
@app_commands.describe(query="A title, author, or topic (e.g. Papal Primacy)")
@app_commands.checks.cooldown(2,10.0,key=lambda i:i.user.id)
async def catalogue_cmd(i:discord.Interaction, query:app_commands.Range[str,1,120]):
    if await bad_query(i,query):return
    await i.response.defer(ephemeral=True,thinking=True)
    client=i.client
    try:
        async with client.work:
            rows, exact=catalogue_search(await client.public_catalogue(),query)
        embed=discord.Embed(title="Catalogue results",description="Exact subject filter" if exact else "Ranked public catalogue matches",url=SITE+"/?q="+quote(query),colour=0x99783B)
        if not rows:embed.description="No matching records."
        for r in rows:
            embed.add_field(name=plain(r.get("title"),200), value=plain(r.get("author"),130)+"\n[Open catalogue record]("+SITE+"/?resource="+quote(r["id"])+")",inline=False)
        await i.followup.send(embed=embed,ephemeral=True,allowed_mentions=ALLOWED)
    except Exception:
        await i.followup.send("The public catalogue is temporarily unavailable.",ephemeral=True,allowed_mentions=ALLOWED)

@group.command(name="text",description="Search words in verified hosted public-domain editions")
@app_commands.describe(query="Words to find in the hosted edition text")
@app_commands.checks.cooldown(2,10.0,key=lambda i:i.user.id)
async def text_cmd(i:discord.Interaction,query:app_commands.Range[str,1,120]):
    if await bad_query(i,query):return
    await i.response.defer(ephemeral=True,thinking=True)
    client=i.client
    try:
        async with client.work:
            editions=await client.public_editions()
            rows=await asyncio.to_thread(client.index.search,query,editions)
        embed=discord.Embed(title="Hosted text search",url=SITE+"/reading-room.html",colour=0x99783B)
        if not editions:
            embed.description="No approved hosted editions are currently published."
        elif not client.text_count:
            embed.description="The hosted text index is empty or still being built."
        elif not rows:
            embed.description="No matching text found in indexed editions. Scanned PDFs may not contain a searchable text layer."
        for eid,h,title,author,publication,fmt,page,snippet in rows:
            link=SITE+("/archive/pdf/"+eid+"#page="+str(page) if fmt=="pdf" else "/reading-room.html?edition="+eid)
            location=("PDF page " if fmt=="pdf" else "Reader chunk ")+str(page)
            if fmt=="txt":location+=" (select this chunk in reader)"
            embed.add_field(name=plain(title,180),value=plain(author,90)+" · "+plain(publication,150)+"\n"+plain(snippet,390)+"\n["+location+"]("+link+")",inline=False)
        await i.followup.send(embed=embed,ephemeral=True,allowed_mentions=ALLOWED)
    except Exception:
        await i.followup.send("Hosted text search is temporarily unavailable.",ephemeral=True,allowed_mentions=ALLOWED)

@group.error
async def command_error(i:discord.Interaction,error:app_commands.AppCommandError):
    text="Please wait a few seconds before searching again." if isinstance(error,app_commands.CommandOnCooldown) else "The command could not complete."
    if i.response.is_done():await i.followup.send(text,ephemeral=True,allowed_mentions=ALLOWED)
    else:await i.response.send_message(text,ephemeral=True,allowed_mentions=ALLOWED)

def main():
    token=os.getenv("DISCORD_BOT_TOKEN","").strip()
    guild=os.getenv("GUILD_ID","").strip()
    if not token or not guild.isascii() or not guild.isdecimal() or not 16<=len(guild)<=22:
        raise SystemExit("Configure bot token and numeric guild ID securely.")
    logging.basicConfig(level=logging.WARNING)
    LOG.setLevel(logging.INFO)
    # Suppress library internals to avoid potentially sensitive diagnostics.
    logging.getLogger("discord").setLevel(logging.CRITICAL)
    try:LibraryBot(discord.Object(id=int(guild))).run(token,log_handler=None)
    except Exception:raise SystemExit("Bot startup failed; check token, guild installation, and connectivity.") from None

if __name__=="__main__":main()
