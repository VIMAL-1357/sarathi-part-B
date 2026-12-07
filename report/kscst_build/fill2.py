from docx.oxml import OxmlElement
from docx.oxml.ns import qn
import re, sys, copy
import docx
from docx.text.paragraph import Paragraph
from docx.shared import Pt, Inches
from docx.enum.text import WD_COLOR_INDEX, WD_ALIGN_PARAGRAPH

SRC, OUT, FIG1, FIG2 = sys.argv[1:5]
d = docx.Document(SRC)
T = d.tables
TODO = "[TO FILL]"

TITLE = "SAARATHI: AGENTIC AI FOR SAFE TRAFFIC SIGNAL CONTROL AND EMERGENCY VEHICLE HANDLING IN INDIAN MIXED TRAFFIC"
THEME_NO = "8"
THEME = "SUSTAINABLE INFRASTRUCTURE, SMART CITIES AND SMART MOBILITY"
SUBTHEME = "SMART MOBILITY, INTELLIGENT TRANSPORT SYSTEMS (ITS) AND CONNECTED MOBILITY"
INST = "B.N.M. INSTITUTE OF TECHNOLOGY, BENGALURU"
DEPT = "ARTIFICIAL INTELLIGENCE AND MACHINE LEARNING"
COURSE = "BACHELOR OF ENGINEERING (B.E.)"
PHOTOS = "/Users/rishi/Personal/final year project/Saarathi/report/photos"
STUDENTS = [("RISHI SHASHIKANTH", "1BG23AI083", True),
            ("P YUKTHESH", "1BG23AI068", False),
            ("VIMAL", "1BG24AI411", False),
            ("B S SANDESH", "1BG24AI403", False)]
CONTACT = {"RISHI SHASHIKANTH": ("8431854461", "rishi.s1575@gmail.com"),
           "P YUKTHESH": ("8431536223", "yuktheshpasuparthy02@gmail.com"),
           "VIMAL": ("9353063615", "vimal134505@gmail.com"),
           "B S SANDESH": ("9110884230", "sandeshbhat881@gmail.com")}
LEADER = "RISHI SHASHIKANTH"


# ---------- helpers ----------
def run(p, text, bold=False, todo=False, size=None):
    r = p.add_run(text)
    r.bold = bold
    r.font.name = "Arial"
    if size: r.font.size = Pt(size)
    if todo: r.font.highlight_color = WD_COLOR_INDEX.YELLOW
    return r

def label(p, value, todo=False, keep=None):
    """Keep the label part of p (text up to keep/colon), append value."""
    t = p.text
    lab = keep if keep is not None else (t.split(":")[0] + ": ")
    for r in p.runs[1:]: r._r.getparent().remove(r._r)
    if p.runs:
        p.runs[0].text = lab
    else:
        run(p, lab)
    v = run(p, value, bold=not todo, todo=todo)
    if p.runs[0].font.size: v.font.size = p.runs[0].font.size

def drop(p):
    p._p.getparent().remove(p._p)

def insert_after(p, text="", style=None):
    new = copy.deepcopy(p._p)
    for child in list(new):
        if child.tag.endswith('}r') or child.tag.endswith('}hyperlink'): new.remove(child)
    p._p.addnext(new)
    np = docx.text.paragraph.Paragraph(new, p._parent)
    if text: run(np, text)
    return np

def fill_section(cell, blocks, keep_heading=True):
    """blocks: list of str | ('b', str) bold line | ('img', path, width) ."""
    paras = cell.paragraphs
    head = paras[0]
    tmpl = paras[1] if len(paras) > 1 else head
    tmpl_xml = copy.deepcopy(tmpl._p)
    for p in paras[1:]: drop(p)
    last = head
    for b in blocks:
        new = copy.deepcopy(tmpl_xml)
        for child in list(new):
            if not child.tag.endswith('}pPr'): new.remove(child)
        ppr = new.find('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}pPr')
        if ppr is not None:  # strip bullets/numbering from instruction lines
            for n in list(ppr):
                if n.tag.endswith('}numPr') or n.tag.endswith('}pStyle'): ppr.remove(n)
        last._p.addnext(new)
        np = docx.text.paragraph.Paragraph(new, cell)
        np.paragraph_format.space_after = Pt(3)
        if isinstance(b, tuple) and b[0] == 'img':
            np.alignment = WD_ALIGN_PARAGRAPH.CENTER
            from docx.enum.text import WD_LINE_SPACING
            np.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
            np.add_run().add_picture(b[1], width=Inches(b[2]))
        elif isinstance(b, tuple) and b[0] == 'cap':
            np.alignment = WD_ALIGN_PARAGRAPH.CENTER
            r = run(np, b[1], size=9); r.italic = True
        elif isinstance(b, tuple) and b[0] == 'b':
            run(np, b[1], bold=True)
        else:
            np.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            # **bold** lead-ins
            parts = re.split(r'(\*\*[^*]+\*\*)', b)
            for part in parts:
                if part.startswith('**'): run(np, part[2:-2], bold=True)
                elif part: run(np, part)
        last = np

def set_cell(cell, text, bold=False, todo=False, left=False):
    p = cell.paragraphs[0]
    for r in p.runs: r._r.getparent().remove(r._r)
    run(p, text, bold=bold, todo=todo)


# ---------- PART A (UPPERCASE) ----------
A = T[0]
c = A.rows[0].cells[1]
if len(c.paragraphs) > 1: drop(c.paragraphs[1])           # "(Please fill in ... UPPERCASE)"
label(A.rows[1].cells[1].paragraphs[0], TITLE, keep="Project Title: ")
label(A.rows[2].cells[1].paragraphs[0],
      "AGENTIC AI; MULTI-AGENT REINFORCEMENT LEARNING (PPO); TRAFFIC SIGNAL CONTROL; MIXED (HETEROGENEOUS) TRAFFIC; "
      "EMERGENCY VEHICLE PRIORITY; SUMO MICROSIMULATION; MAX-PRESSURE CONTROL; PASSENGER CAR UNIT (PCU)",
      keep="Keywords: ")
c = A.rows[3].cells[1]
ps = c.paragraphs
label(ps[7], THEME_NO); label(ps[8], THEME); label(ps[9], SUBTHEME)
for p in ps[1:7]: drop(p)
ps = A.rows[4].cells[1].paragraphs
label(ps[1], INST)
label(ps[2], COURSE)
label(ps[3], DEPT)
label(ps[4], "VISVESVARAYA TECHNOLOGICAL UNIVERSITY (VTU), BELAGAVI (AUTONOMOUS INSTITUTION)")
label(ps[5], "BENGALURU URBAN")
label(ps[6], "B.N.M. INSTITUTE OF TECHNOLOGY, 12TH MAIN ROAD, 27TH CROSS, BANASHANKARI 2ND STAGE, BENGALURU – 560 070")
ps = A.rows[5].cells[1].paragraphs
label(ps[1], "DR. SUNITHA R", keep="Project Guide Name: ")
label(ps[2], "ASSOCIATE PROFESSOR")
label(ps[3], DEPT)
label(ps[4], "sunithar@bnmit.in")
label(ps[5], "+91 9743388941")
label(ps[7], "NOT APPLICABLE", keep="Project Co-Guide Name: ")
for i in (8, 9, 10, 11): label(ps[i], "—")

# Student team table
S = T[1]
for i, (name, usn, lead) in enumerate(STUDENTS, start=1):
    r = S.rows[i].cells
    set_cell(r[1], "")
    r[1].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
    r[1].paragraphs[0].add_run().add_picture(f"{PHOTOS}/{('rishi', 'yukthesh', 'vimal', 'sandesh')[i-1]}.jpg", width=Inches(0.65))
    set_cell(r[2], "MR. " + name + ("\n(TEAM LEADER)" if lead else ""), bold=True)
    set_cell(r[3], usn or TODO, todo=usn is None)
    dp = [p for p in r[4].paragraphs if p.text.strip()]
    for p, v in zip(dp, ("B.E", "AI&ML", "8th")): label(p, v)
    mob, mail = CONTACT[name]
    set_cell(r[5], "GENERAL", bold=True)
    for r_ in r[5].paragraphs[0].runs: r_.font.size = Pt(7.5)
    set_cell(r[6], "+91\u00a0" + mob, bold=True)
    set_cell(r[7], mail, bold=True)
    set_cell(r[7], mail.replace("@", "\n@"), bold=True)
    for r_ in r[6].paragraphs[0].runs + r[7].paragraphs[0].runs: r_.font.size = Pt(8.5)
for row in S.rows:
    row._tr.get_or_add_trPr().append(OxmlElement('w:cantSplit'))
    for c_ in row.cells:
        for p_ in c_.paragraphs: p_.alignment = WD_ALIGN_PARAGRAPH.LEFT
T[2].rows[-1]._tr.get_or_add_trPr().append(OxmlElement('w:cantSplit'))
# header: (BLOCK LETTERS)
hp = S.rows[0].cells[2].paragraphs[-1]
hr = hp.add_run("(BLOCK LETTERS)"); hr.bold = True; hr.font.name = "Arial"
if hp.runs[0].font.size: hr.font.size = hp.runs[0].font.size
# fit student table to the width of the other boxes
W = sum(c.width for c in T[2].rows[0].cells)
TW = [430, 1100, 1550, 1200, 1150, 960, 1400, 1751]          # twips, sums to the boxes' 9541
new = [int(w * W / sum(TW)) for w in TW]
for row in S.rows:
    for c_, w in zip(row.cells, new): c_.width = w
for gc, w in zip(S._tbl.tblGrid.findall(qn('w:gridCol')), new): gc.set(qn('w:w'), str(w // 635))
tw = S._tbl.tblPr.find(qn('w:tblW'))
if tw is not None: tw.set(qn('w:w'), str(W // 635)); tw.set(qn('w:type'), 'dxa')
S._tbl.tblPr.find(qn('w:tblInd')).set(qn('w:w'), T[2]._tbl.tblPr.find(qn('w:tblInd')).get(qn('w:w')))
for m in S._tbl.tblPr.find(qn('w:tblCellMar')):
    if m.tag in (qn('w:start'), qn('w:end')): m.set(qn('w:w'), '60')
for row in S.rows[1:]:
    c = row.cells
    for k, sz in ((2, 8.5), (3, 8.5), (4, 8.5), (5, 8), (6, 8), (7, 7)):
        for p_ in c[k].paragraphs:
            for r_ in p_.runs: r_.font.size = Pt(sz); r_.font.name = "Arial"
for c_ in S.rows[0].cells[1:]:
    for p_ in c_.paragraphs:
        for r_ in p_.runs: r_.font.size = Pt(8)
# manual "3. " / "5. " / "6. " items -> same list numbering/indent as their siblings
for cell_ in (A.rows[3].cells[1], A.rows[4].cells[1]):
    num = [p_ for p_ in cell_.paragraphs if p_._p.find('.//' + qn('w:numPr')) is not None]
    for p_ in cell_.paragraphs:
        m_ = re.match(r'\s*\d+\.\s*', p_.text)
        if num and m_ and p_._p.find('.//' + qn('w:numPr')) is None:
            p_._p.remove(p_._p.pPr); p_._p.insert(0, copy.deepcopy(num[0]._p.pPr))
            n_ = len(m_.group(0))
            for r_ in p_.runs:
                k_ = min(n_, len(r_.text)); r_.text = r_.text[k_:]; n_ -= k_
                if n_ == 0: break

# Note box under team table + coordinator
NOTES = [
 "The Name of each student and all other information furnished above shall be as per the official records of the College / Institution.",
 "The Category (SC / ST / OBC / GEN) shall be furnished strictly as per the College/Institution records. This information is collected only to ascertain the number of students from different categories who have submitted and/or been selected for projects. It shall not constitute or imply any reservation/quota in the selection or sanction of projects.",
 "A recent passport-size colour photograph, preferably taken within the last six months, shall be pasted/uploaded in the space provided for each student.",
 "Photographs shall be clear, front-facing and of good quality, with the student's face clearly visible.",
 "All student names shall be entered in CAPITAL LETTERS, exactly as they should appear on the certificates. The names shall be carefully checked for spelling and other errors. The same information will be used for preparation of certificates. KSCST shall not be responsible for errors in certificates arising from incorrect or misspelled names furnished in the proposal.",
 "The Team Leader shall be clearly indicated by adding \u201c(TEAM LEADER)\u201d against the respective student's name.",
 "A maximum of four students may be included in a project team.",
 "The details furnished in this section will be used by KSCST for student identification, project evaluation, official correspondence, and participation in the Annual State-Level Poster Presentation and Exhibition."]
nc = T[2].rows[0].cells[1]
for p_ in nc.paragraphs[1:]: drop(p_)
np_ = nc.paragraphs[0]; np_.text = ""
r_ = np_.add_run("Note:"); r_.bold = True; r_.italic = True; r_.font.size = Pt(10)
for k, t_ in enumerate(NOTES, 1):
    q = nc.add_paragraph(); q.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    pf = q.paragraph_format; pf.left_indent = Pt(16); pf.first_line_indent = Pt(-16)
    pf.space_after = Pt(2); pf.space_before = Pt(0); pf.line_spacing = 1.0
    r_ = q.add_run(f"{k}.\t{t_}"); r_.italic = True; r_.font.size = Pt(9.5)
ps = T[2].rows[1].cells[1].paragraphs
for i, k, v in zip((1, 2, 3, 4), ("SPP Coordinator Name: ", None, None, None),
                   ("DR. REKHA P", "PROFESSOR", "rekhap@bnmit.in", "+91 9986266795")):
    ps[i].text = ps[i].text.rstrip("\n")
    label(ps[i], v, keep=k)


# ---------- PART B ----------
B = T[3]
cell = lambda i: B.rows[i].cells[-1]

fill_section(cell(1), [
    "**Background.** Bengaluru has one of the most congested road networks in India. Its signals are run by a mix of "
    "fixed-time plans and the Bengaluru Adaptive Traffic Control System (BATCS), which now covers about 169 junctions. "
    "Public statements credit BATCS with 15–33% shorter travel times, but no method, baseline or data has been published, "
    "so the claim cannot be checked independently.",
    "**Existing scenario.** Almost all open tools for testing signal controllers assume lane-disciplined traffic. "
    "Bengaluru traffic is different: about 70% of vehicles are two-wheelers that filter through gaps to the stop line, "
    "mixed with autos, cars, buses and trucks. A controller that ranks first in a lane-based test may not rank first here. "
    "A 2026 Hyderabad study (EquiFlow) found that a plain fixed-time plan beat its AI controller.",
    "**Emergency vehicles.** The city handles roughly 3,000 ambulance trips a day. Bengaluru Traffic Police have piloted "
    "geofenced green signals at 10 junctions. However, the delay that such priority causes to cross traffic, and the time "
    "junctions take to recover, are not measured or published.",
    "**Need.** A fair, open and repeatable way to test signal controllers on Indian mixed traffic before a city buys or "
    "tunes them, and a safe controller that can be compared on that test honestly.",
    "**Beneficiaries.** Traffic police and city planners (BTP, DULT, BBMP/GBA), researchers in intelligent transport, "
    "signal-system vendors who need a neutral test, and road users including ambulance services.",
])

fill_section(cell(2), [
    "**Simulators and benchmarks.** SUMO [1] is the standard open microscopic traffic simulator. RESCO [2] and LibSignal [3] "
    "provide reinforcement-learning (RL) benchmarks for signal control, but all of them use lane-based Western or Chinese "
    "networks and count vehicles, not Passenger Car Units (PCU).",
    "**Controllers.** Max-pressure control [4] is a strong rule-based method with stability guarantees. RL methods such as "
    "PressLight [5] and MA2C [6] report gains over fixed-time plans, but mostly on lane-based traffic and often without "
    "paired seeds or confidence intervals.",
    "**Indian mixed traffic.** Saturation-flow and delay models for non-lane-based traffic exist [7], [8], and Indian RL "
    "studies combine max-pressure with RL for heterogeneous traffic [9]. These works study single junctions or one city "
    "network and do not release an open, multi-area test with a common protocol. IRC:106 [10] provides the PCU values used "
    "in Indian practice.",
    "**Emergency vehicles.** RL methods such as EMVLight [11] reduce emergency-vehicle travel time, but the cost to other "
    "traffic and the recovery time are rarely reported, and never for lane-less traffic.",
    "**Commercial products and patents.** Adaptive systems such as SCATS, SCOOT and BATCS are closed; their performance "
    "claims cannot be reproduced.",
    "**Research gaps.** (1) No open, multi-area SUMO benchmark for lane-less Indian traffic with PCU and two-wheeler "
    "filtering. (2) No test of whether controller rankings survive these traffic assumptions. (3) No measurement of the "
    "cost and recovery time of ambulance priority in such traffic.",
])

fill_section(cell(3), [
    "Indian cities have no fair, open and repeatable way to test traffic-signal controllers on lane-less mixed traffic. "
    "Existing benchmarks assume lane discipline and count vehicles instead of PCU, so their rankings may not hold in "
    "Bengaluru. Learning-based controllers are rarely tested with honest statistics and often lack hard safety limits, "
    "and the cost of ambulance signal priority to the rest of the traffic is not measured. There is a need for safe, "
    "cooperating AI agents at junctions that handle both everyday mixed traffic and emergency vehicles, tested fairly.",
])

fill_section(cell(4), [
    "1. **To design** a common test protocol (same routes, random seeds, warm-up, demand cut-off and drain time) for 4 real "
    "Bengaluru areas: the Old Airport Road signal pair, Silk Board, Trinity and Domlur.",
    "2. **To develop** an open SUMO test track with mixed vehicles, two-wheeler gap filtering and PCU-based demand, "
    "rebuilt by a single command.",
    "3. **To develop** an agentic AI controller (one AI agent per junction) in which a PPO agent selects between two safe max-pressure rules, "
    "under a safety shell that always enforces minimum/maximum green, yellow and all-red times, and agents "
    "share short messages with neighbouring junctions.",
    "4. **To evaluate** five controllers (fixed-time, actuated, tuned PCU max-pressure, message-aware max-pressure without "
    "AI, and Saarathi) using 10 paired seeds × 2 demand levels with 95% confidence intervals and all failed runs reported.",
    "5. **To evaluate** whether the controller ranking changes under a robustness sweep (filtering on/off, PCU vs vehicle "
    "counts, a second PCU set) and on an area the controller never trained on.",
    "6. **To measure** ambulance travel time, extra delay to other traffic (vehicle-minutes) and junction recovery time "
    "under ambulance priority.",
    "7. **To validate** the simulation against real traffic counts from one Old Airport Road junction, recorded with a "
    "Raspberry Pi camera unit and counted offline, with one time window held out, and against open Pune counts as a "
    "second-city check.",
])

fill_section(cell(5), [
    "**What is new.** An open, multi-area SUMO benchmark for lane-less Indian mixed traffic that uses PCU and two-wheeler "
    "filtering, together with a direct test of whether controller rankings survive these assumptions. We also measure "
    "the cost and recovery time of ambulance priority in this traffic. We found no published work that does these.",
    "**Agentic design.** Each junction is an autonomous AI agent that observes its own PCU queues, decides by choosing "
    "a safe control rule, and communicates with its neighbours (multi-agent reinforcement learning). The agents are "
    "small learned policies, not large language models, so they run in real time on ordinary hardware.",
    "**How it differs.** Existing benchmarks [2], [3] are lane-based and count vehicles. Indian studies [7]–[9] model "
    "single junctions or one network without a shared protocol. Our controller never sets raw signal phases: the AI only "
    "chooses between proven max-pressure rules, and a hard safety shell always applies, so it cannot produce an unsafe "
    "signal plan. A message-aware max-pressure baseline with no AI separates the gain from neighbour messages from the "
    "gain from learning.",
    "**Why it is innovative.** The result is useful whatever the outcome: if the AI wins, the win is shown fairly; if it "
    "ties or loses, the benchmark explains why, which is still new evidence for Indian cities. We do not claim a digital "
    "twin, real deployment or a comparison with BATCS; all controller results are from simulation.",
])

fill_section(cell(6), [
    "**Overall methodology.** The project has two parts that feed one evaluation (Fig. 1).",
    ('img', FIG1, 6.0),
    ('cap', "Fig. 1: System architecture of Saarathi (Part A: test track, Part B: safe controller, Evaluation)."),
    "**Part A – Test track.** Road networks for the 4 areas are imported from OpenStreetMap into SUMO with the sublane "
    "model. Demand is generated in PCU with a realistic vehicle mix (two-wheelers, autos, cars, buses, trucks) and "
    "two-wheeler gap filtering. Every controller runs with the same routes and seeds, a fixed warm-up period, a demand "
    "cut-off and a drain time. Delay includes time spent waiting to enter the network, so gridlocked runs cannot look good.",
    "**Part B – Saarathi agentic controller.** Every junction runs its own AI agent (one shared PPO policy). At each decision point the agent observes local "
    "PCU queues and a short message from each neighbour agent (PCU released, expected arrival time, ambulance flag). It chooses "
    "either local max-pressure or max-pressure plus the incoming neighbour platoon. A safety shell enforces minimum and "
    "maximum green, yellow and all-red. When an ambulance is detected, agents along its route coordinate to give it priority (ambulance mode), and the system logs the delay to others and the "
    "recovery time. The agents train on 3 areas and are tested on the 4th.",
    ('img', FIG2, 4.2),
    ('cap', "Fig. 2: SUMO rendering of the Old Airport Road study area (mixed vehicles, sublane model)."),
    "**Experimental plan.** (i) Time one full paired run; (ii) 10 paired seeds × 2 demand levels for each controller; "
    "(iii) robustness sweep; (iv) unseen-area test; (v) ambulance scenarios; (vi) field check: a Raspberry Pi camera unit records "
    "one Old Airport Road junction in 3 sessions (peak and off-peak) from a building or footbridge; vehicle counts by class "
    "are extracted offline with YOLOv8 and a tracker, only aggregated counts are kept, and one session is held out for "
    "validation. A preliminary 3-seed run on one corridor already shows PCU max-pressure "
    "reducing mean delay from 69.4 s to 46.5 s per trip compared with fixed-time; this will be re-tested with the full protocol.",
    "**Software/Hardware.** SUMO (sublane model, TraCI/libsumo), Python, PyTorch, Stable-Baselines3 (PPO), NumPy/pandas/SciPy, "
    "matplotlib, OpenStreetMap data, Git. Hardware: student laptops and the department computing lab for simulation "
    "and training; a Raspberry Pi 4 with a camera module for field data collection.",
])

fill_section(cell(7), [
    "1. **Software:** the open Saarathi test track (SUMO networks, demand files, common protocol and evaluation scripts) "
    "released under an open licence, with a one-command rebuild of all results.",
    "2. **Software:** the Saarathi agentic AI controller (trained per-junction PPO agents, safety shell, neighbour messages, ambulance mode).",
    "3. **Dataset:** per-class, per-minute traffic counts from one Old Airport Road junction, extracted from the Pi camera recordings.",
    "4. **Decision-support tool / report:** one main results table, one ambulance-cost table and a robustness report "
    "that a city can use to test a controller before adopting it.",
    "5. **Research paper** submitted to a conference (target: SUMO User Conference 2027) and the final project report.",
])

fill_section(cell(8), [
    "**Technical:** an open, repeatable way to compare signal controllers on Indian mixed traffic, and evidence on "
    "whether lane-based results transfer to Indian roads.",
    "**Social:** fairer and more transparent evaluation of public spending on smart signals; measured trade-offs for "
    "ambulance priority that can inform the traffic police SOP.",
    "**Environmental:** controllers that cut delay and stops reduce idling fuel use and emissions; the test track lets "
    "such gains be checked before roll-out.",
    "**Economic:** cities can screen controllers in simulation at near-zero cost before buying or tuning hardware.",
    "**Industrial:** vendors and start-ups get a neutral test for products aimed at Indian traffic.",
    "**Academic:** open code, data and a paper that other students and researchers can reuse and extend.",
    "**Potential users:** Bengaluru Traffic Police, DULT, BBMP/GBA, Smart City SPVs, ITS researchers, signal vendors and "
    "emergency medical services.",
])

# Relevance ticks
c = cell(9)
TICK = {"SDGs": " – SDG 3 (health), SDG 9 (infrastructure), SDG 11 (sustainable cities)",
        "Karnataka Priority Sector": " – urban mobility",
        "Healthcare": " – ambulance priority",
        "Smart Cities": "", "Digital India": " – open digital tools", "Others": None}
ps = c.paragraphs
drop(ps[1])
for p in c.paragraphs[1:]:
    for k, extra in TICK.items():
        if k in p.text:
            if k == "Others":
                label(p, "INTELLIGENT TRANSPORT SYSTEMS", keep="☑\tOthers: ")
            else:
                for r in p.runs:
                    if "□" in r.text: r.text = r.text.replace("□", "☑")
                if extra: run(p, extra)
            for r in p.runs: r.bold = True

# Work plan Oct 2026 - Feb 2027
wp = cell(10).tables[0]
months = ["Oct 2026", "Nov 2026", "Dec 2026", "Jan 2027", "Feb 2027"]
for j, m in enumerate(months, start=1): set_cell(wp.rows[0].cells[j], m, bold=True)
plan = {"Literature Survey": [1], "Design": [1, 2], "Development": [2, 3], "Testing": [3, 4],
        "Validation": [4], "Final Report": [4, 5]}
for row in wp.rows[1:]:
    for j in plan.get(row.cells[0].text.strip(), []):
        set_cell(row.cells[j], "✓", bold=True)
        row.cells[j].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER

# Facilities
c = cell(11)
drop(c.paragraphs[1])
fac = c.tables[0]
vals = ["Department of AI & ML computing laboratory with networked PCs and internet.",
        "Student laptops; department workstation for simulation and RL training.",
        "Open-source: SUMO, Python, PyTorch, Stable-Baselines3, YOLOv8, QGIS/OSM tools, Git; no licence cost.",
        "Raspberry Pi 4 camera unit for field data collection, budgeted below.",
        "Not required.",
        "Central library and e-journal access (IEEE/Elsevier), campus internet, seminar halls."]
for row, v in zip(fac.rows, vals): set_cell(row.cells[1], v)

# Major requirements
fill_section(cell(12), [
    ('b', "Hardware"), "Existing laptops and department computers for simulation and training.",
    "Field data unit: Raspberry Pi 4 Model B, 2 GB – ₹4,300; Raspberry Pi Camera Module 3 Wide – ₹3,500; 32 GB microSD "
    "card – ₹400; case and tripod/clamp mount – ₹500; 10,000 mAh USB-C power bank for recording without a socket – ₹700. "
    "Total about ₹9,400.",
    ('b', "Software"), "SUMO, Python, PyTorch, Stable-Baselines3, YOLOv8, QGIS / OpenStreetMap data; all open-source and free.",
    ('b', "Consumables"), "Printing of the report and poster.",
    ('b', "Field Studies"), "Recording at one Old Airport Road junction in 3 sessions of 30–60 minutes, peak and off-peak, "
                           "from a building or footbridge; permission letter from the institution and intimation to the local traffic police.",
])

# Budget: actual estimate
c = cell(13)
label(c.paragraphs[0], "", keep="Budget Estimate:")
for p in c.paragraphs[1:]: drop(p)
bt = c.tables[0]
budget = {"Equipment": "9,400", "Consumables": "300", "Fabrication": "0", "Software": "0",
          "Field Survey": "0", "Testing": "0", "Miscellaneous": "0", "Total": "9,700"}
for row in list(bt.rows[1:]):
    key = row.cells[0].text.strip()
    hit = next(k for k in budget if key.startswith(k))
    set_cell(row.cells[1], "₹" + budget[hit], bold=(hit == "Total"))
run(c.add_paragraph(), "List of materials / modules with cost:", bold=True, size=10)
for k_, (item, cost) in enumerate([
        ("Raspberry Pi 4 Model B (2 GB)", "4,300"),
        ("Raspberry Pi Camera Module 3 Wide (12 MP, HDR)", "3,500"),
        ("32 GB microSD card (A2)", "400"),
        ("Case and tripod / clamp mount", "500"),
        ("10,000 mAh USB-C power bank (field recording)", "700"),
        ("Report and poster printing (Consumables)", "300")], 1):
    q = c.add_paragraph(); q.paragraph_format.left_indent = Pt(16); q.paragraph_format.space_after = Pt(0)
    run(q, f"{k_}. {item} – ₹{cost}", size=10)
q = c.add_paragraph(); q.paragraph_format.left_indent = Pt(16)
run(q, "Total – ₹9,700", bold=True, size=10)
for p_ in c.paragraphs:
    for r_ in p_.runs: r_.font.name = "Arial"

# References (IEEE) — start on a new page
fill_section(cell(14), [
    "[1] P. A. Lopez et al., “Microscopic traffic simulation using SUMO,” in Proc. 21st IEEE Int. Conf. Intelligent "
    "Transportation Systems (ITSC), 2018, doi: 10.1109/ITSC.2018.8569938.",
    "[2] J. Ault and G. Sharon, “Reinforcement learning benchmarks for traffic signal control,” in Proc. NeurIPS "
    "Datasets and Benchmarks Track, 2021.",
    "[3] H. Mei, X. Lei, L. Da, B. Shi, and H. Wei, “LibSignal: An open library for traffic signal control,” "
    "Machine Learning, 2023, doi: 10.1007/s10994-023-06412-y.",
    "[4] P. Varaiya, “Max pressure control of a network of signalized intersections,” Transportation Research Part C, "
    "vol. 36, pp. 177–195, 2013.",
    "[5] H. Wei et al., “PressLight: Learning max pressure control to coordinate traffic signals in arterial network,” "
    "in Proc. 25th ACM SIGKDD Int. Conf. Knowledge Discovery & Data Mining, 2019, doi: 10.1145/3292500.3330949.",
    "[6] T. Chu, J. Wang, L. Codecà, and Z. Li, “Multi-agent deep reinforcement learning for large-scale traffic signal "
    "control,” IEEE Trans. Intelligent Transportation Systems, 2020, doi: 10.1109/TITS.2019.2901791.",
    "[7] R. K. Padinjarapat and T. V. Mathew, “Estimation of saturation flow for non-lane based mixed traffic streams,” "
    "Transportmetrica B: Transport Dynamics, 2020, doi: 10.1080/21680566.2020.1781708.",
    "[8] A. Khadhir, A. Bhaskar, L. Vanajakshi, and M. M. Haque, “Development of a theoretical delay model for "
    "heterogeneous and less lane-disciplined traffic conditions,” Journal of Advanced Transportation, 2022, "
    "doi: 10.1155/2022/3260945.",
    "[9] A. Agarwal et al., “Dynamic traffic signal control for heterogeneous traffic conditions using max pressure and "
    "reinforcement learning,” Expert Systems with Applications, 2024, doi: 10.1016/j.eswa.2024.124416.",
    "[10] Indian Roads Congress, IRC:106-1990, Guidelines for Capacity of Urban Roads in Plain Areas. New Delhi: IRC, 1990.",
    "[11] H. Su, Y. D. Zhong, J. Y. J. Chow, B. Dey, and L. Jin, “EMVLight: A multi-agent reinforcement learning "
    "framework for an emergency vehicle decentralized routing and traffic signal control system,” Transportation "
    "Research Part C, 2023, doi: 10.1016/j.trc.2022.103955.",
    "[12] J. Schulman, F. Wolski, P. Dhariwal, A. Radford, and O. Klimov, “Proximal policy optimization algorithms,” "
    "arXiv:1707.06347, 2017.",
    "[13] R. M. Savithramma and R. Sumathi, “Intelligent traffic signal controller for heterogeneous traffic using "
    "reinforcement learning,” Green Energy and Intelligent Transportation, 2023, doi: 10.1016/j.geits.2023.100124.",
])

# Payment details (row 15): drop instructions, mark blanks
c = cell(15)
ps = c.paragraphs
for p in ps[1:10]: drop(p)
for p in c.paragraphs:
    t = p.text
    if t.startswith("Mode of Payment"): label(p, "UPI")
    elif t.startswith("Transaction"): label(p, "UTR 322696324786 / Transaction ID T2611280035298516310527")
    elif t.startswith("Date of Payment"): label(p, "28/11/2026")
    elif t.startswith("Name of Bank"): label(p, "AXIS BANK")
    elif t.startswith("Name of Account"): label(p, "RISHI SHASHIKANTH")
    elif t.startswith("UPI ID"): label(p, "8431854461@ybl")
    elif "Copy of UPI" in t:
        for r_ in p.runs: r_.text = r_.text.replace("\u2610", "\u2611")

# Signature tables (Part B row 16 and declaration T[5])
for tbl in (cell(16).tables[0], T[5]):
    for i, (name, usn, lead) in enumerate(STUDENTS, start=1):
        set_cell(tbl.rows[i].cells[1], name + ("\n(TEAM LEADER)" if lead else ""))
        for c_ in tbl.rows[i].cells: c_.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.LEFT
        set_cell(tbl.rows[i].cells[2], usn or TODO, todo=usn is None)

# ---------- Declaration / Endorsement paragraphs ----------
P = d.paragraphs
def blank(p, value):
    t = p.text
    m = re.search(r'_{3,}', t)
    lab = t[:m.start()].replace("(IN CAPITAL LETTERS) ", "")
    for r in p.runs[1:]: r._r.getparent().remove(r._r)
    p.runs[0].text = lab
    v = run(p, value, bold=True)
    if p.runs[0].font.size: v.font.size = p.runs[0].font.size
blank(P[57], TITLE); blank(P[58], f"THEME {THEME_NO}: {THEME}"); blank(P[59], SUBTHEME)
blank(P[60], DEPT); blank(P[61], INST)
blank(P[84], STUDENTS[0][0] + f" ({STUDENTS[0][1]})")
blank(P[85], STUDENTS[1][0] + f" ({STUDENTS[1][1]})")
blank(P[86], STUDENTS[2][0] + f" ({STUDENTS[2][1]})")
blank(P[87], STUDENTS[3][0] + f" ({STUDENTS[3][1]})")
p = P[89]
for r in p.runs[1:]: r._r.getparent().remove(r._r)
p.runs[0].text = "are bonafide final-year students of the Department of "
run(p, DEPT, bold=True); run(p, ", pursuing "); run(p, COURSE, bold=True)
run(p, " at "); run(p, INST, bold=True); run(p, ".")

# ---------- signature blocks ----------
COORD = ("DR. REKHA P", "rekhap@bnmit.in", "9986266795")
GUIDE = ("DR. SUNITHA R", "sunithar@bnmit.in", "9743388941")
HOD = ("DR. SHEBA SELVAM", "hodaiml@bnmit.in", "9994338474")
PRIN = (None, "principal@bnmit.in", "8026711781")
def sign(cellrows, who):
    name, mail, ph = who
    if name:
        cap = next(p_ for p_ in cellrows[0].paragraphs if p_.text.strip())
        np_ = cap.insert_paragraph_before(); np_.alignment = cap.alignment
        run(np_, name, bold=True).font.name = "Arial"
    label(cellrows[1].paragraphs[0], mail); label(cellrows[2].paragraphs[0], ph)
    for c_ in cellrows[1:]: c_.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.LEFT
for t_ in (T[4], T[6]):
    for j, who in ((0, COORD), (1, GUIDE)): sign([t_.rows[r_].cells[j] for r_ in range(3)], who)
for j, who in ((0, GUIDE), (1, COORD), (2, HOD)): sign([T[7].rows[r_].cells[j] for r_ in range(3)], who)
sign([T[8].rows[r_].cells[2] for r_ in range(3)], PRIN)
for t_ in (T[4], T[6], T[7], T[8]):   # signature blocks never split across pages
    for row in t_.rows:
        row._tr.get_or_add_trPr().append(OxmlElement('w:cantSplit'))
        if row is not t_.rows[-1]:
            for c_ in row.cells:
                for p_ in c_.paragraphs: p_.paragraph_format.keep_with_next = True

# ---------- Fee page ----------
F = T[9]
def fee(i, val, todo=False):
    cs = F.rows[i].cells
    cc = cs[-1]
    pre = ": " if cc._tc is cs[1]._tc else ""
    set_cell(cc, pre + (val if not todo else ""), bold=True)
    if todo: run(cc.paragraphs[0], TODO, todo=True)
fee(0, TITLE); fee(1, LEADER); fee(2, "rishi.s1575@gmail.com"); fee(3, "+91 8431854461")
F = T[10]
fee(0, "322696324786"); fee(1, "T2611280035298516310527"); fee(2, "RISHI SHASHIKANTH, +91 8431854461"); fee(3, "AXIS BANK")
fee(5, "28/11/2026"); fee(6, "12:35 AM"); fee(7, "UPI (PHONEPE)")
# keep fee page on one page: drop spacer before signature table, trim its blank lines
sig = d.tables[11]._tbl
prev = sig.getprevious()
if prev is not None and prev.tag.endswith('}p') and not ''.join(prev.itertext()).strip(): prev.getparent().remove(prev)
for c_ in d.tables[11]._cells:
    blanks = [p_ for p_ in c_.paragraphs if not p_.text.strip()]
    for p_ in blanks[1:]: drop(p_)
for c_, nm in zip(d.tables[11].rows[0].cells, (LEADER, "DR. SUNITHA R")):
    cap = next(p_ for p_ in c_.paragraphs if p_.text.strip())
    np_ = cap.insert_paragraph_before(); np_.alignment = cap.alignment
    run(np_, nm, bold=True).font.name = "Arial"

W='{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
for row in B.rows:
    for p in row.cells[-1].paragraphs:
        if not p.text.strip() and p._p.find('.//'+W+'numPr') is not None and p._p.find('.//'+W+'drawing') is None:
            drop(p)
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
# drop KSCST instructional notes (form says delete before submitting); keep header
body = d.element.body; kids = list(body); on = False
for e in kids:
    if e.tag != qn('w:p'): break
    t = ''.join(e.itertext())
    if t.startswith('NOTE:'): on = True
    if on: body.remove(e)
    if on and t.startswith('* ~'): break
import re as _re
from docx.text.paragraph import Paragraph
PAT = _re.compile(r"\s*\((Maximum \d+ words|Please [^)]*|BLOCK LETTERS|Block Letters|if applicable|IN CAPITAL LETTERS|12 digits|NEFT / UPI, PLEASE SPECIFY|To be (signed|issued)[^)]*)\)")
def cut(p, a, b):  # delete chars [a,b) of paragraph text across runs
    pos = 0
    for r in p.runs:
        t = r.text; n = len(t); lo, hi = max(a - pos, 0), min(b - pos, n)
        if lo < hi: r.text = t[:lo] + t[hi:]
        pos += n
for pe in list(body.iter(qn('w:p'))):
    p = Paragraph(pe, None)
    while (m := PAT.search(p.text)): cut(p, m.start(), m.end())
# tick mandatory attachments
on = False
for e in body:
    t = ''.join(e.itertext())
    if 'Mandatory Attachment' in t: on = True
    if t.strip().startswith('DECLARATION'): break
    if on:
        for tn in e.iter(qn('w:t')): tn.text = tn.text.replace('☐', '☑')
# empty page-break paragraphs -> pageBreakBefore on next paragraph; drop blank paragraphs before them
def blankp(e):
    return e is not None and e.tag == qn('w:p') and not ''.join(e.itertext()).strip() and e.find('.//'+qn('w:drawing')) is None and e.find('.//'+qn('w:sectPr')) is None
for e in list(body):
    if e.tag != qn('w:p') or ''.join(e.itertext()).strip(): continue
    br = [b for b in e.iter(qn('w:br')) if b.get(qn('w:type')) == 'page']
    nxt = e.getnext()
    if not br or nxt is None or nxt.tag != qn('w:p') or e.find('.//'+qn('w:sectPr')) is not None: continue
    Paragraph(nxt, None).paragraph_format.page_break_before = True
    while blankp(e.getprevious()): body.remove(e.getprevious())
    body.remove(e)
# trim 2 of the 5 blank lines after Part B so attachments stay on page 11
for _ in range(2):
    e = B._tbl.getnext()
    if blankp(e): body.remove(e)
# declaration fits 2 pages: fewer blank lines under its heading and before signatures
for e in list(body):
    if ''.join(e.itertext()).strip() == '(From the Project Team)':
        while blankp(e.getnext()): body.remove(e.getnext())
        break
e = T[5]._tbl.getnext()
if blankp(e): body.remove(e)
# Part A: tighter line spacing so the whole student table fits on page 2
# (form rows carry large blank minimum heights meant for handwriting; drop them)
for row in list(A.rows)[3:]:
    for h in list(row._tr.iter(qn('w:trHeight'))): h.getparent().remove(h)
    row._tr.get_or_add_trPr().append(OxmlElement('w:cantSplit'))
    for p_ in row.cells[-1].paragraphs:
        p_.paragraph_format.line_spacing = 1.0
        p_.paragraph_format.space_after = Pt(2)
# declaration body 10.5 pt so it ends on its 2nd page; signature table never split
on = False
for e in body:
    t = ''.join(e.itertext()).strip()
    if t == 'DECLARATION': on = True; continue
    if on and t.startswith('Student Details'): break
    if on and e.tag == qn('w:p'):
        for r_ in Paragraph(e, None).runs: r_.font.size = Pt(10.5)
        pf = Paragraph(e, None).paragraph_format; pf.space_after = Pt(3); pf.space_before = Pt(0); pf.line_spacing = 1.0
k = list(body); sig = k[k.index(T[5]._tbl) + 1:]
sig = next(x for x in sig if x.tag == qn('w:tbl'))
for tr in sig.iter(qn('w:tr')): tr.get_or_add_trPr().append(OxmlElement('w:cantSplit'))
# keep work plan, facilities and budget rows whole
for i in (10, 11, 13):
    B.rows[i]._tr.get_or_add_trPr().append(OxmlElement('w:cantSplit'))
for tc in d.element.body.iter(qn('w:tc')):
    if tc[-1].tag == qn('w:tbl'): tc.append(OxmlElement('w:p'))
hr.text = "(BLOCK LETTERS)"   # form header, kept despite the bracket cleanup
# References start on a new page: split Part B table before them
tr_ = cell(14)._tc.getparent(); tbl_ = tr_.getparent()
new_ = OxmlElement('w:tbl')
for ch in (tbl_.find(qn('w:tblPr')), tbl_.find(qn('w:tblGrid'))): new_.append(copy.deepcopy(ch))
for r_ in tbl_.findall(qn('w:tr'))[tbl_.findall(qn('w:tr')).index(tr_):]: new_.append(r_)
br_ = OxmlElement('w:p'); rr_ = OxmlElement('w:r'); b_ = OxmlElement('w:br'); b_.set(qn('w:type'), 'page')
rr_.append(b_); br_.append(rr_)
tbl_.addnext(br_); br_.addnext(new_)
d.save(OUT)
print("saved", OUT)
