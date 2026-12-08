"""Extract (section, comment) rows from .pdf / .docx / .xlsx / .xlsm table files."""
import io

HEADER_KEYS = ("part", "section", "location", "page", "document", "chapter")


def _clean(v):
    return " ".join(str(v).split()) if v is not None else ""


def _is_header(c1, c2):
    return len(c2) < 40 and "comment" in c2.lower() and len(c1) < 40 and any(k in c1.lower() for k in HEADER_KEYS)


def _rows_from_table(table):
    rows = []
    for r in table:
        cells = [_clean(c) for c in r]
        if len(cells) < 2:
            continue
        c1, c2 = cells[0], cells[1]
        if not c2 or _is_header(c1, c2):
            continue
        rows.append((c1, c2))
    return rows


def parse_pdf(data):
    import pdfplumber
    rows = []
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        for page in pdf.pages:
            for table in page.extract_tables():
                rows += _rows_from_table(table)
    return rows


def parse_docx(data):
    import docx
    document = docx.Document(io.BytesIO(data))
    rows = []
    for t in document.tables:
        rows += _rows_from_table([[c.text for c in r.cells] for r in t.rows])
    return rows


def parse_xlsx(data):
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    rows = []
    for ws in wb.worksheets:
        rows += _rows_from_table([list(r) for r in ws.iter_rows(values_only=True)])
    return rows


PARSERS = {".pdf": parse_pdf, ".docx": parse_docx, ".xlsx": parse_xlsx, ".xlsm": parse_xlsx}


def parse_file(filename, data):
    ext = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in PARSERS:
        raise ValueError("Unsupported file type. Use .pdf, .docx, .xlsx or .xlsm.")
    rows = PARSERS[ext](data)
    if not rows:
        raise ValueError("No table with a comment column was found in the file.")
    return rows
