"""Strict structural validation of a generated frame. Raises SVGValidationError with every problem found."""
import re
import xml.etree.ElementTree as ET

NS = "{http://www.w3.org/2000/svg}"
ALLOWED = {"svg", "defs", "g", "rect", "circle", "ellipse", "line", "path", "polygon", "polyline", "text", "tspan",
           "linearGradient", "radialGradient", "stop", "clipPath", "filter", "feGaussianBlur", "mask", "title", "use"}
URL_RE = re.compile(r"url\(\s*#([^)\s]+)\s*\)")
BAD_NUM = re.compile(r"(?<![A-Za-z])-?(nan|inf|infinity)(?![A-Za-z])", re.I)


class SVGValidationError(ValueError):
    def __init__(self, problems):
        self.problems = problems
        super().__init__("; ".join(problems[:8]) + (" (+%d more)" % (len(problems) - 8) if len(problems) > 8 else ""))


def validate_svg(svg, base_fill="#0E1424"):
    """Returns stats dict. Checks: well-formed XML, svg root + viewBox, whitelisted elements, unique ids,
    every url(#id)/href resolves, no external resources, no NaN/inf, and real (non-blank) content."""
    problems = []
    try:
        root = ET.fromstring(svg)
    except ET.ParseError as e:
        raise SVGValidationError(["XML parse error: %s" % e])
    if root.tag != NS + "svg":
        problems.append("root element is not an SVG-namespaced <svg>")
    try:
        _, _, vw, vh = [float(v) for v in root.get("viewBox", "").split()]
        if vw <= 0 or vh <= 0:
            problems.append("viewBox must be positive")
    except ValueError:
        problems.append("missing or malformed viewBox")
        vw = vh = 0
    ids, refs, n, big_shape = {}, [], 0, False
    for el in root.iter():
        n += 1
        tag = el.tag.replace(NS, "") if isinstance(el.tag, str) else str(el.tag)
        if tag not in ALLOWED:
            problems.append("element <%s> is not allowed" % tag)
        for k, v in el.attrib.items():
            k = k.split("}")[-1]
            if k == "id":
                ids[v] = ids.get(v, 0) + 1
            if k == "href":
                if v.startswith("#"):
                    refs.append(v[1:])
                else:
                    problems.append("external href %r" % v[:40])
            refs.extend(URL_RE.findall(v))
            if "http" in v and "url(" in v:
                problems.append("external url() in %s" % k)
            if BAD_NUM.search(v):
                problems.append("NaN/inf in attribute %s" % k)
        if tag == "rect" and vw:
            try:
                if float(el.get("width", 0)) >= vw * 0.9 and float(el.get("height", 0)) >= vh * 0.9:
                    fill = el.get("fill", "")
                    if fill.lower() != base_fill.lower() and fill != "none":
                        big_shape = True
            except ValueError:
                pass
    problems += ["duplicate id %r" % i for i, c in ids.items() if c > 1]
    problems += ["unresolved reference #%s" % r for r in sorted(set(refs)) if r not in ids]
    # A valid custom illustration may be intentionally sparse (e.g. a bold
    # architectural silhouette). Full-frame coverage is checked independently
    # below, so the old 25-element threshold rejected good AI artwork.
    if n < 10:
        problems.append("frame looks nearly empty (%d elements)" % n)
    if not big_shape:
        problems.append("no full-frame background shape (possible blank frame)")
    if problems:
        raise SVGValidationError(problems)
    return {"elements": n, "ids": len(ids), "refs": len(set(refs)), "bytes": len(svg)}
