// Bind the exported layout to the review state without loading the design editor.
const screenTemplate = document.getElementById("bill-screen").content.firstElementChild;
const attributeNames = {
  class: "className", for: "htmlFor", tabindex: "tabIndex", maxlength: "maxLength", inputmode: "inputMode",
  onclick: "onClick", onchange: "onChange", oninput: "onInput", onkeydown: "onKeyDown", oncancel: "onCancel", onsubmit: "onSubmit",
  "stroke-width": "strokeWidth", "stroke-linecap": "strokeLinecap",
  "stroke-linejoin": "strokeLinejoin", "fill-rule": "fillRule", "clip-rule": "clipRule"
};
function resolveBinding(scope, path) {
  return path.split(".").reduce((value, name) => value?.[name], scope);
}
function interpolate(text, scope) {
  const exact = /^\{\{([\w.]+)\}\}$/.exec(text);
  if (exact) return resolveBinding(scope, exact[1]);
  return text.replace(/\{\{([\w.]+)\}\}/g, (_, path) => resolveBinding(scope, path) ?? "");
}
function inlineStyle(text) {
  const style = {};
  for (const declaration of text.split(";")) {
    const index = declaration.indexOf(":");
    if (index < 0) continue;
    const key = declaration.slice(0, index).trim().replace(/-([a-z])/g, (_, c) => c.toUpperCase());
    style[key] = declaration.slice(index + 1).trim();
  }
  return style;
}
function renderNode(node, scope, key) {
  if (node.nodeType === Node.TEXT_NODE) return interpolate(node.textContent, scope);
  if (node.nodeType !== Node.ELEMENT_NODE) return null;
  const tag = node.localName;
  if (tag === "mf-install") return React.createElement(PwaInstall, {key});
  if (tag === "mf-upload-status") return React.createElement(UploadStatus, {key});
  if (tag === "mf-version") return React.createElement(ReleaseVersion, {key});
  const children = (values) => Array.from(node.childNodes, (child, i) => renderNode(child, values, i));
  if (tag === "sc-if") {
    return interpolate(node.getAttribute("value"), scope)
      ? React.createElement(React.Fragment, {key}, ...children(scope)) : null;
  }
  if (tag === "sc-for") {
    const list = interpolate(node.getAttribute("list"), scope) || [];
    return list.map((item, i) => React.createElement(React.Fragment, {key: item?.id ?? i},
      ...children({...scope, [node.getAttribute("as")]: item})));
  }
  const props = {key};
  for (const {name, value} of node.attributes) {
    const resolved = interpolate(value, scope);
    props[attributeNames[name] || name] = name === "style" ? inlineStyle(resolved) : resolved;
  }
  return React.createElement(tag === "mf-select" ? "select" : tag, props, ...children(scope));
}
function renderScreen(values) {
  return renderNode(screenTemplate, values, "screen");
}
