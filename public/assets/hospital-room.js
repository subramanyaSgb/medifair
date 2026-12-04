/* Only user-entered calendar inputs. No photos, names, rates or provider calls. */
class HospitalRoomCheck extends React.Component {
  constructor(props) {
    super(props);
    this.state = {open:false, admitted:'', discharged:'', charged:'', convention:'', confirmed:false,
      working:false, result:null, error:''};
    this.request = null;
  }
  componentWillUnmount() { this.abort(); }
  abort() {
    const previous = this.request;
    this.request = null;
    previous?.abort();
  }
  edit(field,value) {
    this.abort();
    this.setState({[field]:value,confirmed:false,working:false,result:null,error:''});
  }
  validCount(value) {
    return /^\d{1,7}$/.test(value) && Number(value) <= 3652059;
  }
  valid() {
    const s = this.state;
    return /^\d{4}-\d{2}-\d{2}$/.test(s.admitted) && /^\d{4}-\d{2}-\d{2}$/.test(s.discharged) &&
      s.admitted <= s.discharged && this.validCount(s.charged) &&
      ['nights','inclusive_calendar_days'].includes(s.convention);
  }
  async compare(event) {
    event.preventDefault();
    const s = this.state;
    if (!this.valid() || !s.confirmed || this.request) return;
    const retry = ' Your confirmed entries are still here. Try again.';
    if (navigator.onLine === false) {
      this.setState({result:null,error:'You’re offline. Reconnect and compare room count again.'});
      return;
    }
    const request = new AbortController();
    this.request = request;
    const timer = setTimeout(()=>request.abort(),15000);
    this.setState({working:true,result:null,error:''});
    try {
      const response = await fetch('/api/v1/hospital-reviews/room-days',{method:'POST',
        signal:request.signal,headers:{'Content-Type':'application/json'},body:JSON.stringify({
          admission_date:s.admitted,discharge_date:s.discharged,charged_count:Number(s.charged),
          convention:s.convention,confirmed:true,
        })});
      const result = response.ok ? await response.json().catch(()=>null) : null;
      if (this.request !== request) return;
      if (response.status === 422) {
        this.setState({error:'These entries could not be checked. Review the printed dates, count and method.'});
      } else if (result?.status === 'compared' && result.convention === s.convention &&
          result.charged_count === Number(s.charged) && Number.isSafeInteger(result.expected_count) &&
          result.expected_count >= 0 && result.expected_count <= 3652059 &&
          result.difference === result.charged_count - result.expected_count &&
          typeof result.assumption === 'string' && result.assumption.trim() &&
          typeof result.scope === 'string' && result.scope.trim()) {
        this.setState({result});
      } else {
        this.setState({error:(request.signal.aborted ? 'Room count took too long.' : 'Room count is unavailable right now.')+retry});
      }
    } catch {
      if (this.request === request) this.setState({error:
        (request.signal.aborted ? 'Room count took too long.' : 'Could not connect to check room count.')+retry});
    } finally {
      clearTimeout(timer);
      if (this.request === request) {
        this.request = null;
        this.setState({working:false});
      }
    }
  }
  render() {
    const h = React.createElement, s = this.state, valid = this.valid();
    const reversed = Boolean(s.admitted && s.discharged && s.admitted > s.discharged);
    const invalidCount = Boolean(s.charged && !this.validCount(s.charged));
    const form = s.open && h('form',{onSubmit:event=>this.compare(event)},
      h('fieldset',null,h('legend',null,'Hospital room count'),
        h('p',null,'Enter the printed dates and count. Only these inputs go to MediFair for this check; no photo or patient details are needed.'),
        h('p',null,'Choose the method shown on the bill. If it isn’t stated, ask the hospital rather than guessing.'),
        h('div',{className:'hospital-room-inputs'},
          h('label',null,'Admission date',h('input',{type:'date',value:s.admitted,onChange:e=>this.edit('admitted',e.target.value)})),
          h('label',null,'Discharge date',h('input',{type:'date',value:s.discharged,
            'aria-invalid':reversed || undefined,'aria-describedby':reversed ? 'room-discharge-error' : undefined,
            onChange:e=>this.edit('discharged',e.target.value)})),
          h('label',null,'Charged room count',h('input',{inputMode:'numeric',value:s.charged,
            'aria-invalid':invalidCount || undefined,'aria-describedby':invalidCount ? 'room-count-error' : undefined,
            onChange:e=>this.edit('charged',e.target.value)})),
          h('label',null,'Counting convention',h('select',{value:s.convention,onChange:e=>this.edit('convention',e.target.value)},
            h('option',{value:''},'Choose the printed method'),
            h('option',{value:'nights'},'Nights (discharge minus admission)'),
            h('option',{value:'inclusive_calendar_days'},'Calendar days (both dates included)')))),
        reversed && h('p',{id:'room-discharge-error',className:'review-reminder'},'Discharge cannot be before admission.'),
        invalidCount && h('p',{id:'room-count-error',className:'review-reminder'},'Enter a whole number from 0 to 3652059.'),
        h('label',{className:'item-confirm'},h('input',{type:'checkbox',checked:s.confirmed,disabled:!valid,
          onChange:e=>{
            this.abort();
            this.setState({confirmed:e.target.checked,working:false,result:null,error:''});
          }}),
          'I confirmed the dates, count and convention'),
        h('button',{type:'submit',disabled:!valid||!s.confirmed||s.working},s.working?'Comparing…':'Compare room count'),
        s.error && h('p',{role:'alert'},s.error),
        s.result && h('div',{role:'status',className:'review-results'},
          h('p',null,`Calendar count: ${s.result.expected_count}`),
          h('p',null,`Charged count: ${s.result.charged_count}`),
          h('p',null,`Count difference: ${s.result.difference}`),
          h('p',null,s.result.assumption),
          h('p',null,s.result.scope),
          s.result.difference!==0 && h('p',null,'Ask the hospital to explain the difference.'))));
    return h('details',{className:'other-lines hospital-room',onToggle:e=>{
      if (!e.currentTarget.open) {
        this.abort();
        this.setState({open:false,admitted:'',discharged:'',charged:'',convention:'',confirmed:false,
          working:false,result:null,error:''});
      } else if (!s.open) this.setState({open:true});
    }},h('summary',null,'Compare hospital room days or nights'),form);
  }
}
