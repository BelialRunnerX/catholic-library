// Rectangles use millionths of the exact PDF page's intrinsic viewport,
// independent of zoom, device resolution and scroll offsets. No PDF bytes are edited.
export const UNIT=1000000;
export function point(rect,x,y){
 if(!(rect.width>0&&rect.height>0)||![x,y,rect.left,rect.top,rect.width,rect.height].every(Number.isFinite))return null;
 return [Math.round(Math.min(1,Math.max(0,(x-rect.left)/rect.width))*UNIT),Math.round(Math.min(1,Math.max(0,(y-rect.top)/rect.height))*UNIT)];
}
export function rectangle(a,b){
 if(!a||!b||a.length!==2||b.length!==2||![...a,...b].every(n=>Number.isInteger(n)&&n>=0&&n<=UNIT))return null;
 const [x0,y0,x1,y1]=[Math.min(a[0],b[0]),Math.min(a[1],b[1]),Math.max(a[0],b[0]),Math.max(a[1],b[1])];
 return x1-x0>=1000&&y1-y0>=1000?{x0,y0,x1,y1}:null;
}
export function valid(r){return !!r&&Number.isInteger(r.x0)&&Number.isInteger(r.x1)&&Number.isInteger(r.y0)&&Number.isInteger(r.y1)&&r.x0>=0&&r.y0>=0&&r.x1<=UNIT&&r.y1<=UNIT&&r.x1-r.x0>=1000&&r.y1-r.y0>=1000;}
export function paint(canvas,rows,draft=null){
 const ctx=canvas.getContext('2d');ctx.clearRect(0,0,canvas.width,canvas.height);
 function box(r,pending){if(!valid(r))return;const x=r.x0/UNIT*canvas.width,y=r.y0/UNIT*canvas.height,w=(r.x1-r.x0)/UNIT*canvas.width,h=(r.y1-r.y0)/UNIT*canvas.height;ctx.fillStyle=pending?'rgba(255,180,38,.35)':'rgba(255,221,66,.32)';ctx.fillRect(x,y,w,h);ctx.strokeStyle=pending?'rgba(174,85,0,.95)':'rgba(177,130,0,.7)';ctx.lineWidth=Math.max(1,canvas.width/1000);ctx.strokeRect(x,y,w,h);}
 for(const r of rows)box(r,false);if(draft)box(draft,true);
}
