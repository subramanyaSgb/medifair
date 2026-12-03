/* Bill images exist only in this mounted screen. Only canvas pixels are uploaded. */
class BillCapture extends React.Component {
  constructor(props) {
    super(props);
    this.state = {ready:false, consent:false, busy:false, text:'', error:'', items:null, report:null, checking:false, cropMode:false,cropRect:null};
    this.canvas = React.createRef();
    this.controller = null;
    this.version = 0;
    this.reviewVersion = 0;
    this.nextItem = 1;
  }
  componentWillUnmount() { this.reviewVersion++; this.version++; this.controller?.abort(); }
  async choose(event) {
    const file = event.target.files[0];
    const version = ++this.version;
    this.reviewVersion++;
    this.controller?.abort();
    this.setState({ready:false, consent:false, text:'', error:'', items:null, report:null, checking:false, busy:false});
    if (!file) return;
    if (!['image/jpeg','image/png'].includes(file.type) || file.size > 8000000) {
      this.setState({error:'Choose a JPEG or PNG photo under 8 MB.'}); return;
    }
    const url = URL.createObjectURL(file);
    try {
      const image = new Image(); image.src = url; await image.decode();
      if (version !== this.version) return;
      if (image.width * image.height > 40000000) throw new Error('size');
      const canvas = this.canvas.current;
      const scale = Math.min(1, 1600 / Math.max(image.width, image.height));
      canvas.width = Math.round(image.width * scale); canvas.height = Math.round(image.height * scale);
      const context = canvas.getContext('2d');
      context.fillStyle = '#fff'; context.fillRect(0,0,canvas.width,canvas.height);
      context.drawImage(image,0,0,canvas.width,canvas.height);
      this.setState({ready:true});
    } catch { if (version === this.version) this.setState({error:'This photo could not be opened. Choose a smaller JPEG or PNG.'}); }
    finally { URL.revokeObjectURL(url); }
  }
  invalidateImage() {
    this.reviewVersion++;
    this.setState({consent:false,text:'',items:null,report:null,checking:false,error:''});
  }
  rotate() {
    const canvas = this.canvas.current;
    const copy = document.createElement('canvas');
    copy.width = canvas.width; copy.height = canvas.height;
    copy.getContext('2d').drawImage(canvas,0,0);
    canvas.width = copy.height; canvas.height = copy.width;
    const ctx = canvas.getContext('2d');
    ctx.translate(canvas.width,0); ctx.rotate(Math.PI/2); ctx.drawImage(copy,0,0);
    this.invalidateImage();
  }
  cancelCrop() {
    this.setState({cropMode:false});

  }
  crop(event) {
    if (!this.start) return;
    const end = this.point(event), [x,y] = this.start;
    const left = Math.max(0,Math.floor(Math.min(x,end[0])));
    const top = Math.max(0,Math.floor(Math.min(y,end[1])));
    const width = Math.min(this.canvas.current.width-left,Math.round(Math.abs(x-end[0])));
    const height = Math.min(this.canvas.current.height-top,Math.round(Math.abs(y-end[1])));
    this.start = null;
    if (width < 10 || height < 10) { this.setState({error:'Drag over a larger part of the photo to crop.'}); return; }
    const source = this.canvas.current;
    const copy = document.createElement('canvas'); copy.width=width; copy.height=height;
    copy.getContext('2d').drawImage(source,left,top,width,height,0,0,width,height);
    source.width=width; source.height=height;
    source.getContext('2d').drawImage(copy,0,0);
    this.setState({cropMode:false,cropRect:null});
    this.invalidateImage();
  }
  point(event) {
    const c = this.canvas.current, r = c.getBoundingClientRect();
    return [(event.clientX-r.left)*c.width/r.width,(event.clientY-r.top)*c.height/r.height];
  }
  redact(event) {
    if (!this.start || this.state.busy) return;
    if (this.state.cropMode) { this.crop(event); return; }
    const end = this.point(event), c = this.canvas.current;
    const ctx = c.getContext('2d'); ctx.fillStyle = '#000';
    ctx.fillRect(Math.min(this.start[0],end[0]),Math.min(this.start[1],end[1]),Math.max(8,Math.abs(end[0]-this.start[0])),Math.max(8,Math.abs(end[1]-this.start[1])));
    this.start = null; this.invalidateImage();
  }
  async read() {
    if (!this.state.ready || !this.state.consent || this.state.busy) return;
    const image = this.canvas.current.toDataURL('image/jpeg',0.85);
    if (image.length > 1333333) { this.setState({error:'This photo exceeds the free reader limit. Choose a smaller photo.'}); return; }
    this.controller = new AbortController();
    const timer = setTimeout(() => this.controller?.abort(),35000);
    this.reviewVersion++; this.setState({busy:true,error:'',text:'',items:null,report:null,checking:false});
    try {
      const response = await fetch('/api/v1/extractions',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({image,consent:true}),signal:this.controller.signal});
      const result = await response.json();
      if (!response.ok) throw new Error(result.error?.message || 'Could not read this bill.');
      this.setState({text:result.text});
    } catch (error) { this.setState({error:error.name === 'AbortError' ? 'Reading stopped. Please retry.' : error.message}); }
    finally { clearTimeout(timer); this.setState({busy:false}); }
  }
  prepare() {
    this.reviewVersion++;
    const lines = this.state.text.split(/\r?\n/).map(line => line.trim()).filter(Boolean);
    const items = [];
    for (const raw of lines) {
      if (/^(?:grand\s+total|sub\s*total|total|net\s+payable|invoice|date|tax|gst|discount|balance|round\s*off)\b/i.test(raw)) continue;
      // Only suggest a column order when three numeric columns are clearly separated.
      const match = raw.match(/^(.+?)\s+(\d+(?:\.\d{1,3})?)\s+([\d,]+(?:\.\d{1,2})?)\s+([\d,]+(?:\.\d{1,2})?)$/);
      if (match) items.push({id:this.nextItem++,raw,description:match[1],quantity:match[2],unit_price:match[3].replace(/,/g,''),amount:match[4].replace(/,/g,''),confirmed:false});
      else if (/\d+\.\d{2}\s*$/.test(raw)) items.push({id:this.nextItem++,raw,description:raw,quantity:'',unit_price:'',amount:'',confirmed:false});
    }
    this.setState({items:items.slice(0,100),report:null,checking:false,error:items.length > 100 ? 'Only the first 100 candidate rows are shown. Split this bill before checking.' : ''});
  }
  updateItem(id, key, value) {
    this.reviewVersion++;
    this.setState(s => ({items:s.items.map(item => item.id === id ? {...item,[key]:value,confirmed:key === 'confirmed' ? value : false} : item),report:null,checking:false}));
  }
  valid(item) {
    return item.description.trim() && /^\d+(?:\.\d{1,3})?$/.test(item.quantity) && Number(item.quantity)>0 && Number(item.quantity)<=100000 &&
      [item.unit_price,item.amount].every(value => /^\d+(?:\.\d{1,2})?$/.test(value) && Number(value)<=100000000);
  }
  async checkItems() {
    const items = this.state.items;
    if (!items?.length || !items.every(item => item.confirmed && this.valid(item)) || this.state.checking) return;
    const revision = ++this.reviewVersion;
    this.setState({checking:true,error:'',report:null});
    try {
      const response = await fetch('/api/v1/bill-reviews',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({lines:items.map(({description,quantity,unit_price,amount,confirmed})=>({description,quantity,unit_price,amount,confirmed}))})});
      const report = await response.json();
      if (!response.ok) throw new Error(report.error?.message || 'Check the entries and try again.');
      if (revision === this.reviewVersion) this.setState({report});
    } catch(error) { if (revision === this.reviewVersion) this.setState({error:error.message}); }
    finally { if (revision === this.reviewVersion) this.setState({checking:false}); }
  }
  renderItems() {
    const h = React.createElement, s = this.state;
    if (!s.items) return null;
    return h('section',{className:'bill-items'},h('p',{className:'eyebrow'},'STEP 3 / CONFIRM ITEMS'),h('h2',null,'Check every item against your photo'),
      h('p',null,'Suggested columns are description, quantity, unit price and amount. OCR can misread or omit rows. Check the order and units, remove non-item rows, and add any missing items. Do not include totals as items.'),
      h('div',{className:'item-list'},s.items.map((item,index)=>h('fieldset',{key:item.id,className:'bill-item'},h('legend',null,`Item ${index+1}`),
        item.raw && h('p',{className:'raw-line'},item.raw),
        h('label',null,'Description',h('input',{value:item.description,maxLength:300,onChange:e=>this.updateItem(item.id,'description',e.target.value)})),
        h('div',{className:'item-numbers'},[['quantity','Quantity'],['unit_price','Unit price'],['amount','Amount']].map(([key,label])=>h('label',{key},label,h('input',{value:item[key],inputMode:'decimal',onChange:e=>this.updateItem(item.id,key,e.target.value)})))),
        h('label',null,h('input',{type:'checkbox',checked:item.confirmed,disabled:!this.valid(item),onChange:e=>this.updateItem(item.id,'confirmed',e.target.checked)}),'I checked this item against the photo'),
        h('button',{onClick:()=>{this.reviewVersion++;this.setState({items:s.items.filter(row=>row.id!==item.id),report:null,checking:false});}},`Remove item ${index+1}`)))),
      h('div',{className:'review-actions'},h('button',{disabled:s.items.length>=100,onClick:()=>{this.reviewVersion++;this.setState({items:[...s.items,{id:this.nextItem++,raw:'',description:'',quantity:'',unit_price:'',amount:'',confirmed:false}],report:null,checking:false});}},'Add missing item'),
        h('button',{disabled:s.checking||!s.items.length||!s.items.every(item=>item.confirmed&&this.valid(item)),onClick:()=>this.checkItems()},s.checking?'Checking...':'Check confirmed items')),
      s.report && h('section',{className:'review-results'},h('h2',null,'Bill arithmetic'),h('p',null,`Source: ${s.report.source} \u00b7 Checked ${s.report.checked_on}`),
        h('p',null,`Entered item total: \u20b9${s.report.total}`),h('ul',null,s.report.lines.map((line,index)=>h('li',{key:index},h('strong',null,line.description),h('div',null,`Quantity \u00d7 unit price: \u20b9${line.expected_amount} \u00b7 Entered amount: \u20b9${line.amount} \u00b7 Difference: \u20b9${line.difference}`)))),
        h('p',null,'A difference is a question to check, not a confirmed overcharge. Discounts, taxes, rounding or pack units may explain it.'),
        h('h3',null,'Medicine price comparison not available'),h('p',null,'No verified reference price or medicine match has been established for these entries. We have not assessed government ceilings, market savings or medicine alternatives.')));
  }
  render() {
    const h = React.createElement, s = this.state;
    return h('section',{className:'bill-capture'},
      h('header',null,h('button',{onClick:this.props.onBack},'Back'),h('div',{className:'capture-brand'},h('strong',null,'MediFair'),h(ReleaseVersion))),
      h('div',{className:'capture-layout'},
        h('div',null,h('p',{className:'eyebrow'},'STEP 2 / BILL PHOTO'),h('h1',null,'Hide your personal details'),
          h('p',null,'Choose a clear bill photo. Drag over names, phone numbers, IDs and other personal details to permanently black them out in the upload.'),
          h('label',null,'Choose bill photo',h('input',{type:'file',accept:'image/jpeg,image/png',disabled:s.busy,onChange:e=>this.choose(e)})),
          s.ready && h('div',{className:'capture-tools'},h('button',{type:'button',disabled:s.busy,onClick:()=>this.rotate()},'Rotate right'),h('button',{type:'button',disabled:s.busy,onClick:()=>this.setState({cropMode:!s.cropMode,cropRect:null,error:''})},s.cropMode?'Cancel crop':'Crop photo')),
          s.cropMode && h('p',{role:'status'},'Drag across the photo to select the area to keep.'),
          h('div',{className:'capture-canvas-wrap',hidden:!s.ready},
            h('canvas',{ref:this.canvas,'aria-label':s.cropMode?'Bill preview. Drag to crop.':'Bill preview. Drag to black out personal details.',onPointerDown:e=>{if(!s.busy){this.start=this.point(e);e.currentTarget.setPointerCapture(e.pointerId);}},onPointerMove:e=>{if(s.cropMode&&this.start){const end=this.point(e), c=this.canvas.current, left=Math.min(this.start[0],end[0]), top=Math.min(this.start[1],end[1]);this.setState({cropRect:{left:(left/c.width*100)+'%',top:(top/c.height*100)+'%',width:(Math.abs(end[0]-this.start[0])/c.width*100)+'%',height:(Math.abs(end[1]-this.start[1])/c.height*100)+'%'}});}},onPointerUp:e=>this.redact(e),onPointerCancel:()=>{this.start=null;this.setState({cropRect:null});}}),
            s.cropMode&&s.cropRect&&h('div',{className:'crop-outline',style:s.cropRect,'aria-hidden':true})),
          s.ready && h('p',null,'To undo redactions, choose the original photo again. You can also redact it with your device’s photo editor before selecting it.')),
        h('aside',null,h('h2',null,'Review before sending'),
          h('p',null,'Only the edited image is sent through MediFair to Groq for text reading. The original file is not uploaded. This screen keeps the image and text in memory until you leave or reload. Groq may retain inputs and outputs for up to 30 days for reliability and abuse review; processing may occur in the United States.'),
          h('label',{className:'capture-consent'},h('input',{type:'checkbox',checked:s.consent,disabled:!s.ready||s.busy,onChange:e=>this.setState({consent:e.target.checked})}),'I have hidden personal details and agree to send this edited image to Groq.'),
          h('button',{className:'capture-primary',disabled:!s.ready||!s.consent||s.busy,onClick:()=>this.read()},s.busy?'Reading bill…':'Read redacted bill'),
          h('p',{role:'status'},s.error),
          s.text && h('div',null,h('h2',null,'Check the extracted text'),h('textarea',{'aria-label':'Extracted bill text',value:s.text,onChange:e=>{this.reviewVersion++;this.setState({text:e.target.value,items:null,report:null,checking:false});}}),h('p',null,'Correct any reading mistakes, then prepare the item list. Keep each item on its own line.'),h('button',{onClick:()=>this.prepare()},'Prepare bill items'))),this.renderItems()));
  }
}
