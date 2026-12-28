"""Add entrance animations and slide transitions to the deck build.js writes.

Every object build.js adds is named "g<N>|...". On each slide, group 0 (the title and its
eyebrow) floats in first, and each later group follows STEP ms after the one before, all
automatically when the slide opens; no clicks are needed. Every slide gets a fade transition.

    python animate.py SANAD-deck.pptx
"""
import re
import sys
import zipfile
from pathlib import Path

STEP, DUR = 260, 650
ELEMENT = re.compile(r"<p:(sp|pic|graphicFrame)>.*?</p:\1>", re.S)
TRANSITION = '<p:transition spd="slow"><p:fade/></p:transition>'


def effect(ids, spid, delay, first):
    a, b, c, d, e = (next(ids) for _ in range(5))
    tgt = f'<p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl>'
    def move(cid, attr, start):
        return (f'<p:anim calcmode="lin" valueType="num"><p:cBhvr><p:cTn id="{cid}" dur="{DUR}" decel="100000" fill="hold"/>{tgt}'
                f'<p:attrNameLst><p:attrName>{attr}</p:attrName></p:attrNameLst></p:cBhvr><p:tavLst>'
                f'<p:tav tm="0"><p:val><p:strVal val="{start}"/></p:val></p:tav>'
                f'<p:tav tm="100000"><p:val><p:strVal val="#{attr}"/></p:val></p:tav></p:tavLst></p:anim>')
    return (f'<p:par><p:cTn id="{a}" presetID="42" presetClass="entr" presetSubtype="0" fill="hold" grpId="0" '
            f'nodeType="{"afterEffect" if first else "withEffect"}"><p:stCondLst><p:cond delay="{delay}"/></p:stCondLst><p:childTnLst>'
            f'<p:set><p:cBhvr><p:cTn id="{b}" dur="1" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst></p:cTn>{tgt}'
            f'<p:attrNameLst><p:attrName>style.visibility</p:attrName></p:attrNameLst></p:cBhvr><p:to><p:strVal val="visible"/></p:to></p:set>'
            f'<p:animEffect transition="in" filter="fade"><p:cBhvr><p:cTn id="{c}" dur="{DUR}"/>{tgt}</p:cBhvr></p:animEffect>'
            f'{move(d, "ppt_x", "#ppt_x")}{move(e, "ppt_y", "#ppt_y+.06")}</p:childTnLst></p:cTn></p:par>')


def timing(targets):
    ids = iter(range(5, 100000))
    effects = "".join(effect(ids, spid, group * STEP, i == 0) for i, (spid, group, _) in enumerate(targets))
    bld = "".join(f'<p:bldP spid="{spid}" grpId="0" animBg="1"/>' if kind == "text" else
                  f'<p:bldGraphic spid="{spid}" grpId="0"><p:bldAsOne/></p:bldGraphic>' if kind == "chart" else ""
                  for spid, _, kind in targets)
    return ('<p:timing><p:tnLst><p:par><p:cTn id="1" dur="indefinite" restart="never" nodeType="tmRoot"><p:childTnLst>'
            '<p:seq concurrent="1" nextAc="seek"><p:cTn id="2" dur="indefinite" nodeType="mainSeq"><p:childTnLst>'
            '<p:par><p:cTn id="3" fill="hold"><p:stCondLst><p:cond delay="indefinite"/><p:cond evt="onBegin" delay="0"><p:tn val="2"/></p:cond></p:stCondLst><p:childTnLst>'
            f'<p:par><p:cTn id="4" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst><p:childTnLst>{effects}</p:childTnLst></p:cTn></p:par>'
            '</p:childTnLst></p:cTn></p:par></p:childTnLst></p:cTn>'
            '<p:prevCondLst><p:cond evt="onPrev" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:prevCondLst>'
            '<p:nextCondLst><p:cond evt="onNext" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:nextCondLst></p:seq>'
            f'</p:childTnLst></p:cTn></p:par></p:tnLst>{"<p:bldLst>" + bld + "</p:bldLst>" if bld else ""}</p:timing>')


def animate_slide(xml):
    targets = []
    for m in ELEMENT.finditer(xml):
        el, tag = m.group(0), m.group(1)
        cnv = re.search(r'<p:cNvPr id="(\d+)" name="([^"]*)"', el)
        if not cnv:
            continue
        spid, name = cnv.groups()
        g = re.match(r"g(\d+)\|", name)
        if g:
            group = int(g.group(1))
        elif '<p:ph type="title"' in el or '<p:ph type="ctrTitle"' in el:
            group = 0
        else:
            continue
        if tag == "sp":
            kind = "text" if re.search(r"<a:t>[^<]", el) else "shape"
        elif tag == "graphicFrame":
            kind = "chart" if "/chart" in el else "table"
        else:
            kind = "pic"
        targets.append((spid, group, kind))
    targets.sort(key=lambda t: t[1])  # stable: keeps drawing order inside a group
    if not targets:
        return xml
    head, tail = xml.split("</p:clrMapOvr>", 1)
    return head + "</p:clrMapOvr>" + TRANSITION + timing(targets) + tail


def main(path):
    path = Path(path)
    tmp = path.with_suffix(".tmp.pptx")
    counts = {}
    with zipfile.ZipFile(path) as zin, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if re.fullmatch(r"ppt/slides/slide\d+\.xml", item.filename):
                xml = data.decode("utf-8")
                if "<p:timing>" in xml:
                    raise SystemExit(f"{item.filename} already animated; rebuild first")
                new = animate_slide(xml)
                counts[item.filename] = new.count('presetClass="entr"')
                data = new.encode("utf-8")
            zout.writestr(item, data)
    tmp.replace(path)
    print("animated", len(counts), "slides,", sum(counts.values()), "objects")


if __name__ == "__main__":
    main(sys.argv[1])
