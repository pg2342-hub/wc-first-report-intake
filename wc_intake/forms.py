"""Render each synthetic packet as the files an intake inbox receives: an email plus PDF attachments,
or scanned page images for faxed packets (no text layer).

DWC-1: the state's item numbers and labels (Rev. 6/10, bilingual), with invented entries.
Employer's report and doctor's first report: the fields a claim setup needs, laid out freely.
"""

from __future__ import annotations

import io
import json
import random
import subprocess
import tempfile
from datetime import date
from pathlib import Path

from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

from .cases_spec import EMPLOYERS, packet

W, H = letter


def us(d: str | None) -> str:
    if not d:
        return ""
    y, m, dd = d.split("-")
    return f"{m}/{dd}/{y}"


class Form:
    def __init__(self, title: str, subtitle: str):
        self.buf = io.BytesIO()
        self.c = canvas.Canvas(self.buf, pagesize=letter)
        self.c.setTitle(title)
        self.y = H - 54
        self.c.setFont("Helvetica-Bold", 12)
        for line in _wrap(title, 78):
            self.c.drawString(48, self.y, line)
            self.y -= 15
        self.c.setFont("Helvetica", 8.5)
        self.c.drawString(48, self.y, subtitle)
        self.y -= 10
        self.c.line(48, self.y, W - 48, self.y)
        self.y -= 18

    def section(self, text: str):
        self.y -= 4
        self.c.setFont("Helvetica-Bold", 10)
        self.c.drawString(48, self.y, text)
        self.y -= 15

    def field(self, label: str, value: str, hand: bool = False):
        self.c.setFont("Helvetica", 8)
        self.c.drawString(48, self.y, label)
        self.y -= 12
        self.c.setFont("Courier-Oblique" if hand else "Courier", 10)
        for line in _wrap(value or "", 88) or [""]:
            self.c.drawString(60, self.y, line)
            self.y -= 12
        self.c.setStrokeGray(0.75)
        self.c.line(60, self.y + 9, W - 48, self.y + 9)
        self.c.setStrokeGray(0)
        self.y -= 6
        if self.y < 70:
            self.c.showPage()
            self.y = H - 54

    def note(self, text: str):
        self.c.setFont("Helvetica-Oblique", 7.5)
        for line in _wrap(text, 120):
            self.c.drawString(48, self.y, line)
            self.y -= 10
        self.y -= 4

    def pdf(self) -> bytes:
        self.c.setFont("Helvetica", 7)
        self.c.drawString(48, 30, "SYNTHETIC TEST DOCUMENT. All names, dates and numbers are invented.")
        self.c.save()
        return self.buf.getvalue()


def _wrap(text: str, n: int) -> list[str]:
    out, cur = [], ""
    for w in text.split():
        if len(cur) + len(w) + 1 > n:
            out.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
    if cur:
        out.append(cur)
    return out


def dwc1(p: dict) -> bytes:
    emp = EMPLOYERS[p["emp"]]
    es = p["lang"] == "es"
    f = Form("Workers' Compensation Claim Form (DWC 1) / Formulario de Reclamo de Compensacion de Trabajadores",
             "State of California, Department of Industrial Relations, Division of Workers' Compensation. Rev. 6/10 item numbers.")
    f.section("Employee: complete this section and see note above. / Empleado: complete esta seccion.")
    f.field("1. Name / Nombre", p["employee"], hand=True)
    f.field("Today's Date / Fecha de hoy", us(p.get("provided")), hand=True)
    f.field("2. Home Address / Direccion residencial", p["home"].split(",")[0], hand=True)
    f.field("3. City / Ciudad    State / Estado    Zip / Codigo postal", ", ".join(p["home"].split(",")[1:]).strip(), hand=True)
    if p.get("cumulative"):
        f.field("4. Date of Injury / Fecha de la lesion", "CT " + p["cumulative"], hand=True)
    else:
        f.field("4. Date of Injury / Fecha de la lesion", us(p["doi"]), hand=True)
    f.field("   Time of Injury / Hora en que ocurrio", p["time"], hand=True)
    f.field("5. Address and description of where injury happened / Direccion y descripcion del lugar donde se lastimo", p["where"], hand=True)
    f.field("6. Describe injury and part of body affected / Describa la lesion y parte del cuerpo afectada",
            f"{p['what']}. {('Parte del cuerpo: ' if es else 'Body part: ') + p['body']}", hand=True)
    f.field("7. Social Security Number / Numero de Seguro Social", "***-**-" + str(1000 + sum(map(ord, p["employee"])) * 7 % 9000)[-4:], hand=True)
    f.field("8. Signature of employee / Firma del empleado", (p.get("signer") or p["employee"]) if p.get("signed", True) else "", hand=True)
    f.section("Employer: complete this section and see note below. / Empleador: complete esta seccion.")
    f.field("9. Name of employer / Nombre del empleador", emp["name"])
    f.field("10. Address / Direccion", emp["addr"])
    f.field("11. Date employer first knew of injury / Fecha en que el empleador supo por primera vez de la lesion", us(p["knew"]))
    f.field("12. Date claim form was provided to employee / Fecha en que se le entrego el formulario al empleado", us(p.get("provided")))
    f.field("13. Date employer received claim form / Fecha en que el empleado devolvio el formulario al empleador", us(p.get("received")))
    f.field("14. Name and address of insurance carrier or adjusting agency", "Self-insured. Claims administered by the program TPA (synthetic)")
    f.field("15. Insurance Policy Number / El numero de la poliza de seguro", emp["policy"])
    f.field("16. Signature of employer representative", "R. Alvarez (HR)" if p["emp"] != "CTY" else "K. Doyle (Risk Mgmt)")
    f.field("17. Title / Titulo", "Benefits Specialist")
    f.field("18. Telephone / Telefono", "(555) 010-" + str(2000 + len(p["employee"]) * 37)[-4:])
    f.note("Employer: You are required to date this form and provide copies to your insurer or claims administrator and to the employee, "
           "dependent or representative who filed the claim within one working day of receipt of the form from the employee.")
    return f.pdf()


def f5020(p: dict) -> bytes:
    emp = EMPLOYERS[p["emp"]]
    f = Form("Employer's Report of Occupational Injury or Illness",
             "Synthetic employer report with the fields a claim setup needs. Not the state Form 5020 layout.")
    f.field("Report date", us(p.get("report_date") or p["knew"]))
    f.field("Employer name", emp["name"])
    f.field("Employer address", emp["addr"])
    f.field("Policy or program number", emp["policy"])
    f.field("Date of injury or onset of illness", us(p.get("doi_5020") or p["doi"]) if not p.get("cumulative") else "Cumulative, onset " + us(p["doi"]))
    f.field("Time of injury", p["time"])
    f.field("Date employer first knew of injury", us(p["knew"]))
    f.field("Employee name", p["employee"])
    f.field("Occupation", p["occupation"])
    f.field("Date of hire", us(p["hire"]))
    f.field("Specific injury and part of body", p["body"] if p["lang"] != "es" else _es_body(p["body"]))
    f.field("How did the injury occur", _en_what(p))
    lost = "Yes" if (p["lost_time"] and not p.get("f5021_off")) else "No"
    f.field("Unable to work for at least one full day after date of injury?", lost)
    f.field("Last day worked", us(p.get("last_worked")))
    f.field("Date returned to work", us(p.get("rtw")))
    f.field("Hospitalized as an inpatient overnight?", "Yes" if p.get("hospital") else "No")
    f.field("Physician or hospital", p.get("doctor", ""))
    if p.get("cumulative"):
        f.field("Comments", "Employee reports symptoms built up over time; no single incident.")
    if p["id"] == "P-025":
        f.field("Did the employee die?", "Yes, at the scene on " + us(p["doi"]))
    return f.pdf()


def f5021(p: dict) -> bytes:
    emp = EMPLOYERS[p["emp"]]
    f = Form("Doctor's First Report of Occupational Injury or Illness",
             "Synthetic physician report with the fields a claim setup needs. Not the state Form 5021 layout.")
    f.field("Patient name", p["employee"])
    f.field("Employer", emp["name"])
    f.field("Date of injury per patient", us(p.get("doi_5021") or p["doi"]) if not p.get("cumulative") else "Gradual onset since " + us(p["doi"]))
    f.field("Date of initial examination", us(p.get("exam")))
    f.field("Patient's description of how the injury occurred", _en_what(p))
    f.field("Findings and diagnosis", p["body"] if p["lang"] != "es" else _es_body(p["body"]))
    f.field("Treatment rendered and plan", p.get("restrictions", ""))
    off = p["lost_time"] or p.get("f5021_off")
    f.field("Is the patient able to perform usual work?", "No, off work. " + p.get("restrictions", "") if off else "Yes")
    f.field("Physician", p.get("doctor", ""))
    return f.pdf()


def _es_body(b: str) -> str:
    return {"Mano derecha": "Right hand", "Espalda baja": "Lower back"}.get(b, b)


def _en_what(p: dict) -> str:
    es = {"P-014": "Cut right hand on the mower blade while cleaning it",
          "P-015": "Lifted a heavy laundry bag and felt low back pain"}
    return es.get(p["id"], p["what"])


def email(p: dict) -> dict:
    emp = EMPLOYERS[p["emp"]]
    contact = "risk.management" if p["emp"] == "CTY" else "hr.benefits"
    slug = "".join(ch for ch in emp["name"].lower() if ch.isalpha())[:12]
    return {"from": f"{contact}@{slug}.example", "to": "intake@tpa.example",
            "subject": f"New claim packet: {p['employee']}", "body": p["email"]}


def fax_pages(pdf: bytes, seed: int) -> list[bytes]:
    """Rasterize at fax resolution, add a slight skew and speckle, drop the text layer."""
    from PIL import Image, ImageFilter
    import numpy as np

    rnd = random.Random(seed)
    out = []
    with tempfile.TemporaryDirectory() as td:
        src = Path(td) / "in.pdf"
        src.write_bytes(pdf)
        subprocess.run(["pdftoppm", "-r", "110", "-gray", "-png", str(src), str(Path(td) / "pg")], check=True)
        for png in sorted(Path(td).glob("pg*.png")):
            im = Image.open(png).convert("L").rotate(rnd.uniform(-1.2, 1.2), expand=False, fillcolor=255)
            a = np.array(im, dtype=np.int16)
            noise = np.random.default_rng(seed).random(a.shape) < 0.004
            a[noise] = 0
            a = np.where(a < 150, 0, 255).astype("uint8")
            im = Image.fromarray(a).filter(ImageFilter.MinFilter(1))
            b = io.BytesIO()
            im.save(b, format="PNG", optimize=True)
            out.append(b.getvalue())
    return out


def render_all(root: Path) -> list[dict]:
    from .cases_spec import CASES

    made = []
    for i, case in enumerate(CASES):
        p = packet(case)
        d = root / p["id"]
        d.mkdir(parents=True, exist_ok=True)
        for old in d.iterdir():
            old.unlink()
        files = []
        for kind in p["docs"]:
            pdf = {"dwc1": dwc1, "f5020": f5020, "f5021": f5021}[kind](p)
            if p["fax"]:
                for k, png in enumerate(fax_pages(pdf, seed=i * 10 + len(files))):
                    name = f"{kind}_fax_p{k + 1}.png"
                    (d / name).write_bytes(png)
                    files.append({"name": name, "kind": kind, "type": "image/png"})
            else:
                (d / f"{kind}.pdf").write_bytes(pdf)
                files.append({"name": f"{kind}.pdf", "kind": kind, "type": "application/pdf"})
        msg = email(p) | {"attachments": [f["name"] for f in files], "received_at": max(v for v in (p.get("received"), p["knew"], p.get("report_date"), p.get("exam")) if v)}
        (d / "email.json").write_text(json.dumps(msg, indent=2), encoding="utf-8")
        made.append({"id": p["id"], "files": files})
    return made


if __name__ == "__main__":
    import sys

    print(json.dumps(render_all(Path(sys.argv[1] if len(sys.argv) > 1 else "data/packets")), indent=1)[:500])
    _ = date
