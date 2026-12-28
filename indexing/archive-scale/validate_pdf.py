"""Resource-bounded structural PDF validation. No rendering, scripts or text claims."""
import json,resource,sys
resource.setrlimit(resource.RLIMIT_AS,(768*1024**2,768*1024**2))
resource.setrlimit(resource.RLIMIT_CPU,(90,90))
from pypdf import PdfReader
with open(sys.argv[1],'rb') as stream:
    pdf=PdfReader(stream,strict=False)
    if pdf.is_encrypted:raise SystemExit(2)
    pages=len(pdf.pages)
    if pages<1 or pages>4000:raise SystemExit(3)
    root=pdf.trailer['/Root']
    if any(k in root for k in ('/OpenAction','/AA','/AcroForm')):raise SystemExit(4)
    names=root.get('/Names')
    if names:
        names=names.get_object()
        if '/JavaScript' in names or '/EmbeddedFiles' in names:raise SystemExit(4)
    print(json.dumps({'pages':pages,'encrypted':False,'document_actions_detected':False,'note':'Structural validation only; title-page/edition completeness review separate.'}))
