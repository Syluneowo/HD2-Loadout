"""Read selected permit tables from the rendered MediaWiki Stratagems page."""

import re
from html.parser import HTMLParser

_PERMITS = {"Offensive_Permit", "Supply_Permit", "Defensive_Permit"}
_COLUMNS = ["Icon", "Name", "Stratagem Code", "Base Cooldown", "Cost", "Unlock Level", "Source"]
_DIRECTIONS = {"Up": "0", "Right": "1", "Down": "2", "Left": "3"}
_TAGS = {
    0: {"a", "img"},
    1: {"a"},
    2: {"div", "span", "img"},
    4: {"a", "span", "img"},
    6: {"a", "small", "span"},
}


def _label(value: str) -> str:
    if (
        not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 ./'’&()\-]{0,95}", value)
        or "//" in value
        or ".." in value
    ):
        raise ValueError("Invalid stratagem name or source")
    return value


def _group(permit: str, name: str) -> str:
    if permit == "Supply_Permit":
        return "支"
    if permit == "Defensive_Permit":
        return "防"
    if name.startswith("Orbital "):
        return "轨"
    if name.startswith("Eagle "):
        return "鹰"
    raise ValueError("Unknown offensive stratagem type")


class _Tables(HTMLParser):
    def __init__(self):
        super().__init__()
        self.heading = False
        self.permit = ""
        self.stack = []
        self.seen = set()
        self.names = set()
        self.sequences = set()
        self.rows = []

    def handle_starttag(self, tag, attrs):
        attr = dict(attrs)
        if not self.stack:
            if tag in ("h2", "h3"):
                self.heading = tag == "h3"
                self.permit = ""
            if self.heading and tag in ("h3", "span") and attr.get("id") in _PERMITS:
                self.permit = attr["id"]
            if tag == "table" and self.permit and "wikitable" in (attr.get("class") or "").split():
                self.stack.append(tag)
                self.row_count = 0
            return

        if len(self.stack) > 16 or len(attr) != len(attrs):
            raise ValueError("Unexpected permit table markup")
        parent = self.stack[-1]
        if tag in ("thead", "tbody") and parent == "table":
            pass
        elif tag == "tr" and parent in ("table", "thead", "tbody"):
            self.cells = []
            self.icon = None
            self.seq = ""
        elif tag == ("th" if self.row_count == 0 else "td") and parent == "tr":
            if len(self.cells) >= len(_COLUMNS) or {"rowspan", "colspan"} & attr.keys():
                raise ValueError("Unexpected permit table column")
            self.cells.append("")
        elif "td" in self.stack:
            column = len(self.cells) - 1
            if tag not in _TAGS.get(column, ()):
                raise ValueError("Unexpected stratagem markup")
            if tag == "a" and "href" in attr and not (attr["href"] or "").startswith("/wiki/"):
                raise ValueError("Unexpected external link")
            if tag == "small":
                self.cells[column] += " "
            if tag == "img":
                if column != 4:  # Ignore the requisition currency image in Cost.
                    self._image(column, attr)
                return
        else:
            raise ValueError("Invalid permit table structure")
        self.stack.append(tag)

    def _image(self, column, attr):
        src = attr.get("src") or ""
        if column == 0:
            if (
                self.icon is not None
                or ".." in src
                or not re.fullmatch(
                    r"/images/[A-Za-z0-9][A-Za-z0-9_.-]{0,144}\.svg\?[0-9a-fA-F]{6,32}", src
                )
            ):
                raise ValueError("Invalid stratagem icon")
            self.icon = "" if "fallback" in src.lower() else src
            return
        arrow = re.fullmatch(r"Stratagem Arrow (Up|Right|Down|Left)\.svg", attr.get("alt") or "")
        if not arrow or (
            "src" in attr
            and not re.fullmatch(rf"/images/Stratagem_Arrow_{arrow[1]}\.svg\?[0-9a-fA-F]{{6,32}}", src)
        ):
            raise ValueError("Invalid stratagem arrow")
        self.seq += _DIRECTIONS[arrow[1]]

    def handle_data(self, data):
        if not self.stack:
            return
        if "th" in self.stack or "td" in self.stack:
            self.cells[-1] += data
            if len(self.cells[-1]) > 512:
                raise ValueError("Oversized permit table field")
        elif data.strip():
            raise ValueError("Unexpected text outside a permit table cell")

    def handle_endtag(self, tag):
        if not self.stack:
            if tag == "h3":
                self.heading = False
            return
        if tag in ("img", "br"):
            return
        if self.stack.pop() != tag:
            raise ValueError("Mismatched permit table tags")
        if tag == "table" and self.row_count < 2:
            raise ValueError("Empty permit table")
        if tag == "tr":
            self._row()
            self.row_count += 1

    def _row(self):
        cells = [" ".join(cell.split()) for cell in self.cells]
        if not self.row_count:
            if cells != _COLUMNS:
                raise ValueError("Unexpected permit table headings")
            return
        if len(cells) != len(_COLUMNS) or cells[0] or cells[2]:
            raise ValueError("Invalid stratagem row")
        name, source = _label(cells[1]), _label(cells[6])
        if (
            not 3 <= len(self.seq) <= 16
            or self.seq == "02130"  # Reinforce is a mission code, never a selectable slot.
            or self.seq in self.sequences
            or name.casefold() in self.names
        ):
            raise ValueError("Invalid or duplicate stratagem")
        self.seen.add(self.permit)
        self.names.add(name.casefold())
        self.sequences.add(self.seq)
        self.rows.append(
            {
                "seq": self.seq,
                "name": name,
                "group": _group(self.permit, name),
                "source": source,
                "icon": self.icon or "",
                "event": source.startswith("Liberty Day"),
            }
        )


def parse_page(html: str) -> list[dict]:
    """Parse all three permit sections or raise ValueError without returning partial data."""
    if not isinstance(html, str) or not 0 < len(html) <= 4_000_000:
        raise ValueError("Invalid wiki page size")
    parser = _Tables()
    try:
        parser.feed(html)
        parser.close()
    except AssertionError as error:
        raise ValueError("Malformed wiki HTML") from error
    if parser.stack or parser.seen != _PERMITS:
        raise ValueError("Incomplete permit tables")
    return parser.rows
