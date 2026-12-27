// Offline integer-cent EOB money-flow Sankey renderer (zero dependencies, no floats).
"use strict";

const SVG_NS = "http://www.w3.org/2000/svg";

const PALETTE = Object.freeze({
  bg: "#ffffff",
  ink: "#111827",
  inkMuted: "#374151",
  border: "#9ca3af",
  billed: "#1d4ed8",      // Blue 700
  allowed: "#0f766e",     // Teal 700
  disallowed: "#4b5563",  // Gray 600
  planPaid: "#15803d",    // Green 700
  patientResp: "#b45309", // Amber 700
  unexplained: "#b91c1c", // Red 700
  disputed: "#7e22ce",    // Purple 700
});

function assertNonNegativeIntCents(value, name) {
  if (!Number.isInteger(value) || value < 0) {
    throw new Error(`Expected non-negative integer cents for ${name}`);
  }
}

function formatCents(cents) {
  const neg = cents < 0;
  const abs = Math.abs(cents);
  if (!Number.isInteger(abs)) {
    throw new Error("Expected integer cents");
  }
  const dollars = Math.trunc(abs / 100);
  const rem = String(abs % 100).padStart(2, "0");
  return `${neg ? "-" : ""}$${dollars.toLocaleString("en-US")}.${rem}`;
}

function computeDeltaCents(billed, allowed, planPaid, patientResp, disputedCents = 0) {
  assertNonNegativeIntCents(billed, "billed");
  assertNonNegativeIntCents(allowed, "allowed");
  assertNonNegativeIntCents(planPaid, "planPaid");
  assertNonNegativeIntCents(patientResp, "patientResp");
  assertNonNegativeIntCents(disputedCents, "disputedCents");

  const disallowedCents = billed - allowed;
  const unexplainedCents = allowed - (planPaid + patientResp);
  const netPatientAfterDisputeCents = patientResp - disputedCents;

  return {
    billedCents: billed,
    allowedCents: allowed,
    disallowedCents,
    planPaidCents: planPaid,
    patientRespCents: patientResp,
    unexplainedCents,
    disputedCents,
    netPatientAfterDisputeCents,
    balanced: disallowedCents >= 0 && unexplainedCents === 0,
  };
}

function escapeXml(text) {
  return String(text)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&apos;");
}

function ribbonPath(x0, y0, h0, x1, y1, h1) {
  const mx = (x0 + x1) / 2;
  return [
    `M ${x0} ${y0}`,
    `C ${mx} ${y0}, ${mx} ${y1}, ${x1} ${y1}`,
    `L ${x1} ${y1 + h1}`,
    `C ${mx} ${y1 + h1}, ${mx} ${y0 + h0}, ${x0} ${y0 + h0}`,
    "Z",
  ].join(" ");
}

function buildMoneyFlowLayout(input, options = {}) {
  const {
    billed,
    allowed,
    planPaid,
    patientResp,
    disputedCents = 0,
  } = input;

  const width = options.width ?? 760;
  const height = options.height ?? 320;
  const padX = 24;
  const padTop = 44;
  const padBottom = 24;
  const nodeWidth = 22;
  const gap = 18;

  const delta = computeDeltaCents(billed, allowed, planPaid, patientResp, disputedCents);
  const maxCents = Math.max(billed, allowed + Math.max(0, delta.disallowedCents), planPaid + patientResp, 1);
  const usableH = Math.max(120, height - padTop - padBottom);
  const scale = (usableH - gap * 2) / maxCents;

  const hOf = (cents) => (cents <= 0 ? 0 : Math.max(6, Math.round(Math.abs(cents) * scale)));

  const col0X = padX;
  const col1X = Math.round(width * 0.36);
  const col2X = Math.round(width * 0.72);

  const billedH = Math.max(24, hOf(billed));
  const billedNode = {
    id: "billed",
    label: "Billed",
    cents: billed,
    x: col0X,
    y: padTop,
    w: nodeWidth,
    h: billedH,
    color: PALETTE.billed,
  };

  const allowedH = allowed > 0 ? Math.max(12, hOf(allowed)) : 0;
  const disallowedH = delta.disallowedCents > 0 ? Math.max(12, hOf(delta.disallowedCents)) : 0;

  let c1Y = padTop;
  const col1Nodes = [];
  if (allowed > 0) {
    col1Nodes.push({
      id: "allowed", label: "Allowed", cents: allowed,
      x: col1X, y: c1Y, w: nodeWidth, h: allowedH, color: PALETTE.allowed,
    });
    c1Y += allowedH + gap;
  }
  if (delta.disallowedCents > 0) {
    col1Nodes.push({
      id: "disallowed", label: "Plan Reduction", cents: delta.disallowedCents,
      x: col1X, y: c1Y, w: nodeWidth, h: disallowedH, color: PALETTE.disallowed,
    });
  }

  let c2Y = padTop;
  const col2Nodes = [];
  if (planPaid > 0) {
    const h = Math.max(12, hOf(planPaid));
    col2Nodes.push({ id: "planPaid", label: "Plan Paid", cents: planPaid, x: col2X, y: c2Y, w: nodeWidth, h, color: PALETTE.planPaid });
    c2Y += h + gap;
  }
  if (patientResp > 0) {
    const h = Math.max(12, hOf(patientResp));
    col2Nodes.push({ id: "patientResp", label: disputedCents > 0 ? "Patient Resp (incl. disputed)" : "Patient Resp", cents: patientResp, x: col2X, y: c2Y, w: nodeWidth, h, color: PALETTE.patientResp });
    c2Y += h + gap;
  }
  if (delta.unexplainedCents !== 0) {
    const h = Math.max(12, hOf(delta.unexplainedCents));
    col2Nodes.push({ id: "unexplained", label: delta.unexplainedCents > 0 ? "Unexplained Gap" : "Over-allocated", cents: delta.unexplainedCents, x: col2X, y: c2Y, w: nodeWidth, h, color: PALETTE.unexplained });
  }

  const links = [];
  let srcOffset = 0;
  for (const target of col1Nodes) {
    const frac = billed > 0 ? Math.min(1, Math.max(0, target.cents / billed)) : 0;
    const h0 = Math.max(4, Math.round(billedH * frac));
    links.push({
      from: billedNode.id, to: target.id, cents: target.cents, color: target.color,
      d: ribbonPath(billedNode.x + billedNode.w, billedNode.y + srcOffset, Math.min(h0, Math.max(4, billedH - srcOffset)), target.x, target.y, target.h),
    });
    srcOffset += h0;
  }

  const allowedNode = col1Nodes.find((n) => n.id === "allowed");
  if (allowedNode) {
    let aOffset = 0;
    for (const target of col2Nodes) {
      const shareBase = Math.max(allowed, 1);
      const frac = Math.min(1, Math.max(0, Math.abs(target.cents) / shareBase));
      const h0 = Math.max(4, Math.round(allowedNode.h * frac));
      links.push({
        from: allowedNode.id, to: target.id, cents: target.cents, color: target.color,
        d: ribbonPath(allowedNode.x + allowedNode.w, allowedNode.y + aOffset, Math.min(h0, Math.max(4, allowedNode.h - aOffset)), target.x, target.y, target.h),
      });
      aOffset += h0;
    }
  }

  return {
    width, height, delta, nodes: [billedNode, ...col1Nodes, ...col2Nodes], links,
    summaryText: `Billed ${formatCents(billed)} -> Allowed ${formatCents(allowed)} | Plan Paid ${formatCents(planPaid)} | Patient Resp ${formatCents(patientResp)}${disputedCents > 0 ? ` | Disputed ${formatCents(disputedCents)}` : ""}${delta.unexplainedCents !== 0 ? ` | Delta ${formatCents(delta.unexplainedCents)}` : ""}`,
  };
}

function renderMoneyFlowSvgString(input, options = {}) {
  const layout = buildMoneyFlowLayout(input, options);
  const { width, height, nodes, links, summaryText, delta } = layout;
  const parts = [
    `<svg xmlns="${SVG_NS}" viewBox="0 0 ${width} ${height}" width="${width}" height="${height}" role="img" aria-label="${escapeXml(summaryText)}" style="background:${PALETTE.bg};font-family:system-ui,-apple-system,sans-serif">`,
    `<title>EOB Money Flow</title>`,
    `<desc>${escapeXml(summaryText)}</desc>`,
    `<text x="24" y="24" font-size="14" font-weight="700" fill="${PALETTE.ink}">EOB Money Flow (integer cents)${delta.unexplainedCents !== 0 ? " — UNBALANCED DELTA" : ""}</text>`,
  ];
  for (const link of links) {
    parts.push(`<path d="${link.d}" fill="${link.color}" fill-opacity="0.28" stroke="${link.color}" stroke-opacity="0.55" stroke-width="1"><title>${escapeXml(`${link.from} to ${link.to}: ${formatCents(link.cents)}`)}</title></path>`);
  }
  for (const node of nodes) {
    const labelX = node.x + node.w + 8;
    const labelY = node.y + Math.max(14, Math.round(node.h / 2) + 4);
    parts.push(`<g data-node="${escapeXml(node.id)}"><rect x="${node.x}" y="${node.y}" width="${node.w}" height="${node.h}" rx="3" fill="${node.color}" stroke="${PALETTE.ink}" stroke-width="1"><title>${escapeXml(`${node.label}: ${formatCents(node.cents)}`)}</title></rect><text x="${labelX}" y="${labelY}" font-size="13" font-weight="700" fill="${PALETTE.ink}">${escapeXml(node.label)}: ${escapeXml(formatCents(node.cents))}</text></g>`);
  }
  parts.push(`<text x="24" y="${height - 8}" font-size="11" fill="${PALETTE.inkMuted}">${escapeXml(summaryText)}</text>`, `</svg>`);
  return parts.join("");
}

function mountMoneyFlowSankey(container, input, options = {}) {
  const layout = buildMoneyFlowLayout(input, options);
  const { width, height, nodes, links, summaryText, delta } = layout;
  const svg = document.createElementNS(SVG_NS, "svg");
  svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
  svg.setAttribute("width", String(width));
  svg.setAttribute("height", String(height));
  svg.setAttribute("role", "img");
  svg.setAttribute("aria-label", summaryText);
  svg.style.background = PALETTE.bg;
  svg.style.fontFamily = "system-ui, -apple-system, sans-serif";
  const titleEl = document.createElementNS(SVG_NS, "title"); titleEl.textContent = "EOB Money Flow"; svg.appendChild(titleEl);
  const header = document.createElementNS(SVG_NS, "text");
  header.setAttribute("x", "24"); header.setAttribute("y", "24"); header.setAttribute("font-size", "14"); header.setAttribute("font-weight", "700"); header.setAttribute("fill", PALETTE.ink);
  header.textContent = `EOB Money Flow (integer cents)${delta.unexplainedCents !== 0 ? " — UNBALANCED DELTA" : ""}`;
  svg.appendChild(header);
  for (const link of links) {
    const path = document.createElementNS(SVG_NS, "path");
    path.setAttribute("d", link.d); path.setAttribute("fill", link.color); path.setAttribute("fill-opacity", "0.28"); path.setAttribute("stroke", link.color); path.setAttribute("stroke-opacity", "0.55"); path.setAttribute("stroke-width", "1");
    const t = document.createElementNS(SVG_NS, "title"); t.textContent = `${link.from} to ${link.to}: ${formatCents(link.cents)}`; path.appendChild(t); svg.appendChild(path);
  }
  for (const node of nodes) {
    const g = document.createElementNS(SVG_NS, "g"); g.setAttribute("data-node", node.id);
    const rect = document.createElementNS(SVG_NS, "rect");
    rect.setAttribute("x", String(node.x)); rect.setAttribute("y", String(node.y)); rect.setAttribute("width", String(node.w)); rect.setAttribute("height", String(node.h)); rect.setAttribute("rx", "3"); rect.setAttribute("fill", node.color); rect.setAttribute("stroke", PALETTE.ink); rect.setAttribute("stroke-width", "1");
    const rt = document.createElementNS(SVG_NS, "title"); rt.textContent = `${node.label}: ${formatCents(node.cents)}`; rect.appendChild(rt);
    const label = document.createElementNS(SVG_NS, "text");
    label.setAttribute("x", String(node.x + node.w + 8)); label.setAttribute("y", String(node.y + Math.max(14, Math.round(node.h / 2) + 4))); label.setAttribute("font-size", "13"); label.setAttribute("font-weight", "700"); label.setAttribute("fill", PALETTE.ink); label.textContent = `${node.label}: ${formatCents(node.cents)}`;
    g.appendChild(rect); g.appendChild(label); svg.appendChild(g);
  }
  const footer = document.createElementNS(SVG_NS, "text");
  footer.setAttribute("x", "24"); footer.setAttribute("y", String(height - 8)); footer.setAttribute("font-size", "11"); footer.setAttribute("fill", PALETTE.inkMuted); footer.textContent = summaryText; svg.appendChild(footer);
  container.replaceChildren(svg);
  return svg;
}

// Expose for browser (file:// safe) and Node smoke tests.
const KeystoneSankey = { formatCents, computeDeltaCents, buildMoneyFlowLayout, renderMoneyFlowSvgString, mountMoneyFlowSankey };
if (typeof window !== 'undefined') window.KeystoneSankey = KeystoneSankey;
if (typeof globalThis !== 'undefined') globalThis.KeystoneSankey = KeystoneSankey;
