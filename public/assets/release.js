const MEDIFAIR_VERSION = '0.2.50';
const releaseInfo = fetch('/healthz', {cache:'no-store'}).then(r => r.ok ? r.json() : null).catch(() => null);
function ReleaseVersion() {
  const [info, setInfo] = React.useState(null);
  React.useEffect(() => {
    let active = true;
    releaseInfo.then(value => { if (active) setInfo(value); });
    return () => { active = false; };
  }, []);
  const outdated = info && info.version !== MEDIFAIR_VERSION;
  const detail = outdated ? 'Update available. Reload to load the latest release.' :
    info?.commit ? `Deployment ${info.commit.slice(0,7)}` : `Release ${MEDIFAIR_VERSION}`;
  return React.createElement('small', {className:'release-version', 'aria-label':'Application version', title:detail},
    `v${MEDIFAIR_VERSION}${outdated ? ' *' : ''}`);
}

function UploadStatus() {
  const h = React.createElement;
  const unknown = 'Could not check current upload status.';
  const [status, setStatus] = React.useState('Checking upload status…');
  const [checking, setChecking] = React.useState(true);
  const request = React.useRef(null);
  async function check() {
    if (request.current) return;
    const controller = new AbortController();
    request.current = controller;
    setChecking(true);
    setStatus('Checking upload status…');
    const timeout = setTimeout(() => controller.abort(), 8000);
    let result = unknown;
    try {
      const response = await fetch('/healthz', {cache:'no-store', signal:controller.signal});
      const value = response.ok ? await response.json() : null;
      if (value?.status === 'ok' && typeof value.uploads_enabled === 'boolean' &&
          typeof value.uploads_disabled === 'boolean' && !(value.uploads_enabled && value.uploads_disabled)) {
        if (value.uploads_disabled) result = 'Bill uploads are paused. Samples still work.';
        else if (value.uploads_enabled) result = 'Bill uploads are enabled. Provider availability has not been tested.';
        else result = 'Bill uploads are not configured on this deployment.';
      }
    } catch {
      // A failed status request is not evidence that uploads are disabled.
    } finally {
      clearTimeout(timeout);
      if (request.current === controller) {
        request.current = null;
        setStatus(result);
        setChecking(false);
      }
    }
  }
  React.useEffect(() => {
    check();
    return () => {
      const pending = request.current;
      request.current = null;
      pending?.abort();
    };
  }, []);
  return h('section',{className:'upload-status','aria-label':'Bill upload status'},
    h('p',{role:'status'},status),
    h('button',{type:'button','aria-disabled':checking,onClick:check},'Check upload status'));
}
