let installPrompt = null;
window.addEventListener('beforeinstallprompt', event => { event.preventDefault(); installPrompt = event; });
window.addEventListener('appinstalled', () => { installPrompt = null; });
if ('serviceWorker' in navigator) {
  window.addEventListener('load', () => { navigator.serviceWorker.register('/sw.js').catch(() => {}); });
}
function PwaInstall() {
  const h = React.createElement, dialog = React.useRef(null);
  async function install() {
    if (installPrompt) {
      const prompt = installPrompt; installPrompt = null;
      try { await prompt.prompt(); await prompt.userChoice; } catch { dialog.current.showModal(); }
    } else { dialog.current.showModal(); }
  }
  return h(React.Fragment,null,
    h('button',{type:'button',className:'nav-icon','aria-label':'Install app',title:'Install app',onClick:install},
      h('svg',{width:22,height:22,viewBox:'0 0 24 24',fill:'none',stroke:'currentColor',strokeWidth:1.7,strokeLinecap:'round',strokeLinejoin:'round','aria-hidden':true},
        h('path',{d:'M12 3v12m-5-5 5 5 5-5M4 16v5h16v-5'}))),
    h('dialog',{ref:dialog,className:'install-dialog','aria-labelledby':'install-title'},
      h('h2',{id:'install-title'},'Install MediFair'),
      h('p',null,'Android: open this site in Chrome or Edge. In the browser menu, choose Install app or Add to Home screen.'),
      h('p',null,'iPhone: open this site in Safari. Tap Share, then Add to Home Screen.'),
      h('p',null,'Already installed? Open MediFair from your home screen. Samples work offline; bill reading and arithmetic checks need internet access.'),
      h('button',{onClick:()=>dialog.current.close()},'Got it')));
}
