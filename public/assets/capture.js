/* Bill images exist only in this mounted screen. Only canvas pixels are uploaded. */
class BillCapture extends React.Component {
  constructor(props) {
    super(props);
    this.state = {ready:false, consent:false, busy:false, text:'', error:''};
    this.canvas = React.createRef();
    this.controller = null;
    this.version = 0;
  }
  componentWillUnmount() { this.version++; this.controller?.abort(); }
  async choose(event) {
    const file = event.target.files[0];
    const version = ++this.version;
    this.controller?.abort();
    this.setState({ready:false, consent:false, text:'', error:'', busy:false});
    if (!file) return;
    if (!['image/jpeg','image/png'].includes(file.type) || file.size > 12000000) {
      this.setState({error:'Choose a JPEG or PNG photo under 12 MB.'}); return;
    }
    const url = URL.createObjectURL(file);
    try {
      const image = new Image(); image.src = url; await image.decode();
      if (version !== this.version) return;
      if (image.width * image.height > 40000000) throw new Error('size');
      const canvas = this.canvas.current;
      const scale = Math.min(1, 1800 / Math.max(image.width, image.height));
      canvas.width = Math.round(image.width * scale); canvas.height = Math.round(image.height * scale);
      const context = canvas.getContext('2d');
      context.fillStyle = '#fff'; context.fillRect(0,0,canvas.width,canvas.height);
      context.drawImage(image,0,0,canvas.width,canvas.height);
      this.setState({ready:true});
    } catch { if (version === this.version) this.setState({error:'This photo could not be opened. Choose a smaller JPEG or PNG.'}); }
    finally { URL.revokeObjectURL(url); }
  }
  point(event) {
    const c = this.canvas.current, r = c.getBoundingClientRect();
    return [(event.clientX-r.left)*c.width/r.width,(event.clientY-r.top)*c.height/r.height];
  }
  redact(event) {
    if (!this.start || this.state.busy) return;
    const end = this.point(event), c = this.canvas.current;
    const ctx = c.getContext('2d'); ctx.fillStyle = '#000';
    ctx.fillRect(Math.min(this.start[0],end[0]),Math.min(this.start[1],end[1]),Math.max(8,Math.abs(end[0]-this.start[0])),Math.max(8,Math.abs(end[1]-this.start[1])));
    this.start = null; this.setState({consent:false,text:''});
  }
  async read() {
    if (!this.state.ready || !this.state.consent || this.state.busy) return;
    const image = this.canvas.current.toDataURL('image/jpeg',0.85);
    if (image.length > 1333333) { this.setState({error:'This photo exceeds the free reader limit. Choose a smaller photo.'}); return; }
    this.controller = new AbortController();
    const timer = setTimeout(() => this.controller?.abort(),35000);
    this.setState({busy:true,error:'',text:''});
    try {
      const response = await fetch('/api/v1/extractions',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({image,consent:true}),signal:this.controller.signal});
      const result = await response.json();
      if (!response.ok) throw new Error(result.error?.message || 'Could not read this bill.');
      this.setState({text:result.text});
    } catch (error) { this.setState({error:error.name === 'AbortError' ? 'Reading stopped. Please retry.' : error.message}); }
    finally { clearTimeout(timer); this.setState({busy:false}); }
  }
  render() {
    const h = React.createElement, s = this.state;
    return h('section',{className:'bill-capture'},
      h('header',null,h('button',{onClick:this.props.onBack},'Back'),h('strong',null,'MediFair / Check my bill')),
      h('div',{className:'capture-layout'},
        h('div',null,h('p',{className:'eyebrow'},'STEP 2 / BILL PHOTO'),h('h1',null,'Hide your personal details'),
          h('p',null,'Choose a clear bill photo. Drag over names, phone numbers, IDs and other personal details to permanently black them out in the upload.'),
          h('label',null,'Choose bill photo',h('input',{type:'file',accept:'image/jpeg,image/png',disabled:s.busy,onChange:e=>this.choose(e)})),
          h('canvas',{ref:this.canvas,hidden:!s.ready,'aria-label':'Bill preview. Drag to black out personal details.',onPointerDown:e=>{if(!s.busy){this.start=this.point(e);e.currentTarget.setPointerCapture(e.pointerId);}},onPointerUp:e=>this.redact(e),onPointerCancel:()=>{this.start=null;}}),
          s.ready && h('p',null,'To undo redactions, choose the original photo again. You can also redact it with your device’s photo editor before selecting it.')),
        h('aside',null,h('h2',null,'Review before sending'),
          h('p',null,'Only the edited image is sent through MediFair to OCR.space for text reading. The original file is not uploaded. This screen keeps the image and text in memory until you leave or reload.'),
          h('label',{className:'capture-consent'},h('input',{type:'checkbox',checked:s.consent,disabled:!s.ready||s.busy,onChange:e=>this.setState({consent:e.target.checked})}),'I have hidden personal details and agree to send this edited image to OCR.space.'),
          h('button',{className:'capture-primary',disabled:!s.ready||!s.consent||s.busy,onClick:()=>this.read()},s.busy?'Reading bill…':'Read redacted bill'),
          h('p',{role:'status'},s.error),
          s.text && h('div',null,h('h2',null,'Check the extracted text'),h('textarea',{'aria-label':'Extracted bill text',value:s.text,onChange:e=>this.setState({text:e.target.value})}),h('p',null,'Text reading only. Item matching and verified price checks for uploaded bills are not available yet. No price findings have been generated.')))));
  }
}
