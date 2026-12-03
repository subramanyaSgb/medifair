const MEDIFAIR_VERSION = '0.2.12';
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
