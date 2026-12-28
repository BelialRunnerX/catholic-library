"""Child parser with finite Linux process resources; no network or output files."""
import io,json,resource,sys
resource.setrlimit(resource.RLIMIT_AS,(512*1024*1024,512*1024*1024))
resource.setrlimit(resource.RLIMIT_CPU,(60,60))
from pypdf import PdfReader
data=sys.stdin.buffer.read(64*1024*1024+1)
if len(data)>64*1024*1024:sys.exit(2)
reader=PdfReader(io.BytesIO(data),strict=False)
if reader.is_encrypted or len(reader.pages)>2000:sys.exit(2)
pages=[]
total=0
for page in reader.pages:
    text=page.extract_text() or ""
    total+=len(text.encode("utf-8"))
    if total>24*1024*1024:sys.exit(2)
    pages.append(text)
sys.stdout.write(json.dumps(pages,ensure_ascii=False))
