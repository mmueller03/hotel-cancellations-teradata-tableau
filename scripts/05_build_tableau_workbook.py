"""Phase 6: write the Tableau workbook (reports/hotel_cancellations_revenue.twb).

The workbook is generated as XML so it can be rebuilt in one command if the data
changes. It reads data/processed/tableau/tableau_fact_bookings.csv, which came
out of Teradata and passed scripts/04_validate_results.py.

Open the .twb in Tableau Desktop (Public Edition works), check each number
against reports/answer_key.txt, then File > Save As > .twbx to pack the data in.

Usage: python scripts/05_build_tableau_workbook.py
"""

import csv
import zipfile
import uuid
from xml.sax.saxutils import escape, quoteattr

from config import REPORTS, TABLEAU_DIR

DS = "federated.hotelbookings"
OBJ = "tableau_fact_bookings.csv_0A1B2C3D4E5F40718293A4B5C6D7E8F9"
CSV = TABLEAU_DIR / "tableau_fact_bookings.csv"
OUT = REPORTS / "hotel_cancellations_revenue.twb"

TYPES = {  # column -> Tableau datatype
    "booking_id": "integer", "hotel": "string", "arrival_date": "date", "arrival_month_start": "date",
    "arrival_year": "integer", "arrival_month_num": "integer", "is_canceled": "integer",
    "reservation_status": "string", "reservation_status_date": "date", "days_cancelled_before_arrival": "integer",
    "lead_time": "integer", "lead_time_band": "string", "lead_time_band_order": "integer",
    "distribution_channel": "string", "market_segment": "string", "deposit_type": "string",
    "customer_type": "string", "is_repeated_guest": "integer", "previous_cancellations": "integer",
    "previous_bookings_not_canceled": "integer", "country": "string", "meal": "string",
    "reserved_room_type": "string", "assigned_room_type": "string", "got_reserved_room": "integer",
    "booking_changes": "integer", "special_requests": "integer", "car_parking_spaces": "integer",
    "adults": "integer", "children": "integer", "babies": "integer", "total_guests": "integer",
    "weekend_nights": "integer", "week_nights": "integer", "total_nights": "integer", "adr": "real",
    "room_nights_sold": "integer", "stay_revenue": "real", "is_exact_copy": "integer",
}
REMOTE = {"integer": 20, "string": 129, "date": 133, "real": 5}
DIMENSION_INTS = {"booking_id", "arrival_year", "arrival_month_num", "is_canceled", "is_repeated_guest",
                  "got_reserved_room", "is_exact_copy", "lead_time_band_order"}

PARAM = "[Parameters].[Parameter 1]"
# One font family. Tableau Book is too thin on white, so body text uses Tableau Medium and titles Tableau Bold.
FONT, FONT_BOLD = "Tableau Medium", "Tableau Bold"
# Near-black for numbers and titles, dark grey for labels: both pass WCAG AA contrast on white (4.5:1 or more).
INK, MUTED, FAINT = "#1A1A1A", "#404040", "#595959"
HEADER_WIDTH = {"hotel": 100, "distribution_channel": 80, "deposit_type": 90, "Calc_GuestType": 110}
# Hotel colours, darker than Tableau's defaults so bars and lines stand out on white.
HOTEL_COLOURS = {"City Hotel": "#1f5a8c", "Resort Hotel": "#c8581a"}
FCP = "_.fcp.ObjectModelEncapsulateLegacy."

# name -> (caption, datatype, role, formula, default format)
CALCS = {
    "Calc_RowWeight": ("Row Weight", "integer", "measure",
                       f"IF {PARAM} OR [is_exact_copy] = 0 THEN 1 ELSE 0 END", None),
    "Calc_Bookings": ("Bookings", "integer", "measure", "SUM([Calc_RowWeight])", "n#,##0"),
    "Calc_CancelRate": ("Cancellation Rate", "real", "measure",
                        "SUM([is_canceled] * [Calc_RowWeight]) / SUM([Calc_RowWeight])", "p0.0%"),
    "Calc_RoomNights": ("Room Nights Sold", "integer", "measure",
                        "SUM([room_nights_sold] * [Calc_RowWeight])", "n#,##0"),
    "Calc_Revenue": ("Revenue", "real", "measure", "SUM([stay_revenue] * [Calc_RowWeight])", "n#,##0"),
    "Calc_RPRN": ("Revenue per Room Night", "real", "measure",
                  "SUM([stay_revenue] * [Calc_RowWeight]) / SUM([room_nights_sold] * [Calc_RowWeight])", "n#,##0"),
    "Calc_LeadTime": ("Avg Lead Time (days)", "real", "measure",
                      "SUM([lead_time] * [Calc_RowWeight]) / SUM([Calc_RowWeight])", "n#,##0"),
    "Calc_Share": ("Share of Bookings", "real", "measure",
                   "SUM([Calc_RowWeight]) / MIN({FIXED [hotel] : SUM([Calc_RowWeight])})", "p0.0%"),
    "Calc_Cancellations": ("Cancellations", "integer", "measure",
                           'SUM(IF [reservation_status] = "Canceled" THEN [Calc_RowWeight] ELSE 0 END)', "n#,##0"),
    "Calc_GuestType": ("Guest Type", "string", "dimension",
                       'IF [is_repeated_guest] = 1 THEN "Repeat guest" ELSE "First-time guest" END', None),

    "Calc_CancelWindow": ("Cancelled How Early", "integer", "dimension",
                          'IF [days_cancelled_before_arrival] <= 7 THEN 1\n'
                          'ELSEIF [days_cancelled_before_arrival] <= 30 THEN 2\n'
                          'ELSEIF [days_cancelled_before_arrival] <= 90 THEN 3\n'
                          'ELSE 4 END', None),
}


# Whole-number bands shown as words. A number sorts in the right order; the alias is what people read.
ALIASES = {
    "lead_time_band_order": {1: "0-7 days", 2: "8-30 days", 3: "31-90 days", 4: "91-180 days",
                             5: "181-365 days", 6: "Over 1 year"},
    "Calc_CancelWindow": {1: "0-7 days", 2: "8-30 days", 3: "31-90 days", 4: "Over 90 days"},
}


def aliases(name):
    if name not in ALIASES:
        return ""
    return "<aliases>" + "".join(f"<alias key='{k}' value={quoteattr(v)} />" for k, v in ALIASES[name].items()) + "</aliases>"


# Short axis titles where several measures sit side by side (repeat-guest panels)
AXIS_TITLES = {"Calc_Share": "Share", "Calc_CancelRate": "Cancel rate",
               "Calc_LeadTime": "Lead time (days)", "Calc_RPRN": "Per room night"}


def uid():
    return "{" + str(uuid.uuid4()).upper() + "}"


def ref(field, kind):
    """Shelf reference. kind: nk (discrete dim), qk (continuous), usr (calc measure)."""
    if kind == "usr":
        return f"[{DS}].[usr:{field}:qk]"
    if kind in ("tmn", "min"):
        return f"[{DS}].[{kind}:{field}:qk]"
    return f"[{DS}].[none:{field}:{kind}]"


def column_def(name):
    if name in CALCS:
        cap, dt, role, formula, fmt = CALCS[name]
        typ = "quantitative" if role == "measure" else "nominal"
        fmt_attr = f" default-format={quoteattr(fmt)}" if fmt else ""
        typ = "quantitative" if role == "measure" else "ordinal" if dt == "integer" else "nominal"
        return (f"<column caption={quoteattr(cap)} datatype='{dt}'{fmt_attr} name='[{name}]' role='{role}' type='{typ}'>"
                f"<calculation class='tableau' formula={quoteattr(formula)} />{aliases(name)}</column>")
    dt = TYPES[name]
    role = "dimension" if dt in ("string", "date") or name in DIMENSION_INTS else "measure"
    typ = {"string": "nominal", "date": "ordinal"}.get(dt, "ordinal" if role == "dimension" else "quantitative")
    cap = name.replace("_", " ").title()
    if name in ALIASES:
        return f"<column caption={quoteattr(cap)} datatype='{dt}' name='[{name}]' role='{role}' type='{typ}'>{aliases(name)}</column>"
    return f"<column caption={quoteattr(cap)} datatype='{dt}' name='[{name}]' role='{role}' type='{typ}' />"


def instance(field, kind):
    if kind == "usr":
        return f"<column-instance column='[{field}]' derivation='User' name='[usr:{field}:qk]' pivot='key' type='quantitative' />"
    if kind in ("tmn", "min"):
        derivation = {"tmn": "Month-Trunc", "min": "Min"}[kind]
        return (f"<column-instance column='[{field}]' derivation='{derivation}' name='[{kind}:{field}:qk]' "
                f"pivot='key' type='quantitative' />")
    typ = "nominal" if kind == "nk" else "quantitative"
    return f"<column-instance column='[{field}]' derivation='None' name='[none:{field}:{kind}]' pivot='key' type='{typ}' />"


def worksheet(name, title, rows, cols, mark, encodings=(), labels=False, filters=()):
    """rows/cols: lists of (field, kind); encodings: list of (channel, field, kind)."""
    """filters: (field, value) keeps only value; (field, "!value") leaves value out.
    Bands that need a fixed order are whole numbers shown with words (ALIASES), so they sort 1, 2, 3."""
    used = set(rows) | set(cols) | {(f, k) for _, f, k in encodings} | {(f, "nk") for f, _ in filters}
    deps = "".join(column_def(c) for c in list(TYPES) + list(CALCS))
    insts = "".join(instance(f, k) for f, k in sorted(used))
    def one_filter(f, v):
        if v.startswith("!"):
            return (f"<filter class='categorical' column='{ref(f, 'nk')}'>"
                    f"<groupfilter function='except' user:ui-domain='database' user:ui-enumeration='exclusive' "
                    f"user:ui-marker='enumerate'><groupfilter function='level-members' level='[none:{f}:nk]' />"
                    f"<groupfilter function='member' level='[none:{f}:nk]' member={quoteattr(chr(34) + v[1:] + chr(34))} />"
                    f"</groupfilter></filter>")
        return (f"<filter class='categorical' column='{ref(f, 'nk')}'>"
                f"<groupfilter function='member' level='[none:{f}:nk]' member={quoteattr(chr(34) + v + chr(34))} "
                f"user:ui-domain='database' user:ui-enumeration='inclusive' user:ui-marker='enumerate' /></filter>")

    filt = "".join(one_filter(f, v) for f, v in filters)

    slices = ("<slices>" + "".join(f"<column>{ref(f, 'nk')}</column>" for f, _ in filters) + "</slices>") if filters else ""
    enc = "".join(f"<{ch} column='{ref(f, k)}' />" for ch, f, k in encodings)
    label_style = ("<style><style-rule element='mark'><format attr='mark-labels-show' value='true' />"
                   "<format attr='mark-labels-cull' value='true' /></style-rule></style>") if labels else ""
    # One look for every sheet: one font, no field-name headers ("Hotel", "Distribution Channel"),
    # no row gridlines or zero lines, softer labels. KPI tiles get large centred numbers.
    kpi = mark == "Text"
    measures = [(f, k, sc) for items, sc in ((rows, "rows"), (cols, "cols")) for f, k in items if k == "usr"]
    hide_axis = labels and mark == "Bar" and len(measures) == 1
    # Axis tidy-up: whole percentages on rate axes, no axis title under month axes (the dates speak for
    # themselves), short titles under the repeat-guest panels.
    axis = []
    for items, scope in ((rows, "rows"), (cols, "cols")):
        for f, k in items:
            r = ref(f, k)
            if f in ("Calc_CancelRate", "Calc_Share"):
                axis.append(f"<format attr='text-format' field='{r}' value='p0%' />")
            if hide_axis and k == "usr":
                axis.append(f"<format attr='display' class='0' field='{r}' scope='{scope}' value='false' />")
            axis_title = "" if k == "tmn" else AXIS_TITLES.get(f) if len([m for m in items if m[1] == "usr"]) > 1 else None
            if axis_title is not None:
                axis.append(f"<format attr='title' class='0' field='{r}' scope='{scope}' value={quoteattr(axis_title)} />"
                            f"<format attr='subtitle' class='0' field='{r}' scope='{scope}' value='' />"
                            f"<format attr='auto-subtitle' class='0' field='{r}' scope='{scope}' value='false' />")
    sheet_style = (
        "<style>"
        f"<style-rule element='worksheet'><format attr='font-family' value='{FONT}' />"
        f"<format attr='color' value='{INK}' />"
        "<format attr='display-field-labels' scope='cols' value='false' />"
        "<format attr='display-field-labels' scope='rows' value='false' /></style-rule>"
        f"<style-rule element='header'><format attr='font-family' value='{FONT}' /><format attr='font-size' value='10' /><format attr='color' value='{MUTED}' />"
        + "".join(f"<format attr='width' field='{ref(f, k)}' value='{HEADER_WIDTH[f]}' />" for f, k in rows if f in HEADER_WIDTH)
        + "</style-rule>"
        f"<style-rule element='axis'><format attr='font-family' value='{FONT}' /><format attr='font-size' value='10' /><format attr='color' value='{MUTED}' />{''.join(axis)}</style-rule>"
        f"<style-rule element='datalabel'><format attr='font-family' value='{FONT}' /><format attr='font-size' value='10' /><format attr='color' value='{INK}' /></style-rule>"  # white on dark cells
        "<style-rule element='gridline'><format attr='line-visibility' scope='rows' value='off' /></style-rule>"
        "<style-rule element='zeroline'><format attr='line-visibility' scope='cols' value='off' />"
        "<format attr='line-visibility' scope='rows' value='off' /></style-rule>"
        + "".join(f"<style-rule element='mark'><encoding attr='color' field='{ref(f, k)}' max='1.6' min='0' "
                  "palette='blue_10_0' type='interpolated' /></style-rule>"  # max above 100% keeps the darkest cell mid-blue
                  for ch, f, k in encodings if ch == "color" and k == "usr")
        + (f"<style-rule element='cell'><format attr='font-size' value='20' /><format attr='font-family' value='{FONT_BOLD}' />"
           f"<format attr='color' value='{INK}' /><format attr='text-align' value='center' />"
           "<format attr='vertical-align' value='top' /><format attr='width' value='150' /></style-rule>" if kpi else "")
        + "</style>")

    def shelf(items):
        dims = [ref(f, k) for f, k in items if k == "nk"]
        meas = [ref(f, k) for f, k in items if k != "nk"]
        # Dimensions nest with "/", several measures sit side by side with "+".
        parts = dims + ([meas[0]] if len(meas) == 1 else ["(" + " + ".join(meas) + ")"] if meas else [])
        if not parts:
            return ""
        return parts[0] if len(parts) == 1 else "(" + " / ".join(parts) + ")"

    return f"""
    <worksheet name={quoteattr(name)}>
      <layout-options><title><formatted-text><run fontcolor='{INK}' fontname='{FONT_BOLD}' fontsize='12'>{escape(title)}</run></formatted-text></title></layout-options>
      <table>
        <view>
          <!-- The first data source listed is the sheet's primary one. Parameters first made every sheet
               "not have a valid data source", because the Parameters source has no connection. -->
          <datasources>
            <datasource caption='Hotel bookings' name='{DS}' />
            <datasource name='Parameters' />
          </datasources>
          <datasource-dependencies datasource='Parameters'>{param_column()}</datasource-dependencies>
          <datasource-dependencies datasource='{DS}'>{deps}{insts}</datasource-dependencies>
          {filt}{slices}
          <aggregation value='true' />
        </view>
        {sheet_style}
        <panes>
          <pane selection-relaxation-option='selection-relaxation-allow'>
            <view><breakdown value='auto' /></view>
            <mark class='{mark}' />
            <encodings>{enc}</encodings>
            {label_style}
          </pane>
        </panes>
        <rows>{shelf(rows)}</rows>
        <cols>{shelf(cols)}</cols>
      </table>
      <simple-id uuid='{uid()}' />
    </worksheet>"""


def param_column():
    return ("<column caption='Include identical rows' datatype='boolean' name='[Parameter 1]' "
            "param-domain-type='list' role='measure' type='nominal' value='true'>"
            "<calculation class='tableau' formula='true' />"
            "<aliases><alias key='false' value='No' /><alias key='true' value='Yes' /></aliases>"
            "<members><member value='true' /><member value='false' /></members></column>")


def datasource():
    cols = "".join(f"<column datatype='{dt}' name='{c}' ordinal='{i}' />" for i, (c, dt) in enumerate(TYPES.items()))
    relation = (f"<relation connection='textscan.hotelbookings' name='tableau_fact_bookings.csv' "
                f"table='[tableau_fact_bookings#csv]' type='table'>"
                f"<columns character-set='UTF-8' header='yes' locale='en_US' separator=','>{cols}</columns></relation>")
    records = "".join(
        f"<metadata-record class='column'><remote-name>{c}</remote-name><remote-type>{REMOTE[dt]}</remote-type>"
        f"<local-name>[{c}]</local-name><parent-name>[tableau_fact_bookings.csv]</parent-name>"
        f"<remote-alias>{c}</remote-alias><ordinal>{i}</ordinal><local-type>{dt}</local-type>"
        f"<aggregation>{'Sum' if dt in ('integer', 'real') else 'Year' if dt == 'date' else 'Count'}</aggregation>"
        f"<contains-null>true</contains-null><object-id>[{OBJ}]</object-id></metadata-record>"
        for i, (c, dt) in enumerate(TYPES.items()))
    defs = "".join(column_def(c) for c in list(TYPES) + list(CALCS))
    directory = TABLEAU_DIR.as_posix()
    return f"""
    <datasource hasconnection='false' inline='true' name='Parameters' version='18.1'>
      <aliases enabled='yes' />
      {param_column()}
    </datasource>
    <datasource caption='Hotel bookings' inline='true' name='{DS}' version='18.1'>
      <connection class='federated'>
        <named-connections>
          <named-connection caption='tableau_fact_bookings' name='textscan.hotelbookings'>
            <connection class='textscan' directory={quoteattr(directory)} filename='tableau_fact_bookings.csv' password='' server='' />
          </named-connection>
        </named-connections>
        {relation.replace("<relation ", "<" + FCP + "false...relation ").replace("</relation>", "</" + FCP + "false...relation>")}
        {relation.replace("<relation ", "<" + FCP + "true...relation ").replace("</relation>", "</" + FCP + "true...relation>")}
        <metadata-records>{records}</metadata-records>
      </connection>
      <aliases enabled='yes' />
      <column caption='tableau_fact_bookings.csv' datatype='table' name='[__tableau_internal_object_id__].[{OBJ}]' role='measure' type='quantitative' />
      {defs}
      {instance("hotel", "nk")}
      <layout dim-ordering='alphabetic' measure-ordering='alphabetic' show-structure='true' />
      <!-- Fixed hotel colours live in the data source, keyed by the field as the sheets use it. -->
      <style><style-rule element='mark'><encoding attr='color' field='[none:hotel:nk]' type='palette'>{''.join(
          f"<map to='{c}'><bucket>&quot;{h}&quot;</bucket></map>" for h, c in HOTEL_COLOURS.items())}</encoding></style-rule></style>
      <!-- Calcs that use the parameter must declare it here, or Tableau marks every sheet invalid. -->
      <datasource-dependencies datasource='Parameters'>{param_column()}</datasource-dependencies>
      <!-- The manifest turns on ObjectModelEncapsulateLegacy, so the relation and the object graph must carry
           Tableau's "_.fcp.ObjectModelEncapsulateLegacy" prefix. A plain <object-graph> is ignored, the data
           source then has no tables in its logical layer, and every chart is blank ("No data available"). -->
      <{FCP}true...object-graph><objects>
        <object caption='tableau_fact_bookings.csv' id='{OBJ}'>
          <properties context=''>{relation}</properties>
        </object>
      </objects></{FCP}true...object-graph>
    </datasource>"""


SHEETS = [
    # name, title, rows, cols, mark, encodings, labels, filters
    ("KPI Bookings", "Bookings", [], [("hotel", "nk")], "Text", [("text", "Calc_Bookings", "usr")], False, ()),
    ("KPI Cancellation Rate", "Cancellation rate", [], [("hotel", "nk")], "Text", [("text", "Calc_CancelRate", "usr")], False, ()),
    ("KPI Revenue per Room Night", "Revenue per room night", [], [("hotel", "nk")], "Text", [("text", "Calc_RPRN", "usr")], False, ()),
    ("KPI Room Nights", "Room nights sold", [], [("hotel", "nk")], "Text", [("text", "Calc_RoomNights", "usr")], False, ()),
    ("Cancel Rate by Channel", "Cancellation rate by booking channel",
     [("distribution_channel", "nk"), ("hotel", "nk")], [("Calc_CancelRate", "usr")], "Bar",
     [("color", "hotel", "nk"), ("text", "Calc_CancelRate", "usr")], True, [("distribution_channel", "!Undefined")]),
    ("Value by Channel", "Revenue per room night by booking channel",
     [("distribution_channel", "nk"), ("hotel", "nk")], [("Calc_RPRN", "usr")], "Bar",
     [("color", "hotel", "nk"), ("text", "Calc_RPRN", "usr")], True, [("distribution_channel", "!Undefined")]),
    ("Segment Trade-off", "Market segments: cancel less (left) and pay more (up). Size = bookings",
     [("Calc_RPRN", "usr")], [("Calc_CancelRate", "usr")], "Circle",
     [("color", "hotel", "nk"), ("size", "Calc_Bookings", "usr"), ("lod", "market_segment", "nk"),
      ("text", "market_segment", "nk")], True, [("market_segment", "!Undefined")]),
    ("Lead Time and Deposit", "Cancellation rate by how far ahead people book, and deposit type",
     [("hotel", "nk"), ("deposit_type", "nk")], [("lead_time_band_order", "nk")], "Square",
     [("color", "Calc_CancelRate", "usr"), ("text", "Calc_CancelRate", "usr")], True, ()),
    ("When People Cancel", "Cancelled bookings by how long before arrival they cancelled",
     [("Calc_Cancellations", "usr")], [("hotel", "nk"), ("Calc_CancelWindow", "nk")], "Bar",
     [("color", "hotel", "nk"), ("text", "Calc_Cancellations", "usr")], True, [("reservation_status", "Canceled")]),
    ("Monthly Revenue per Room Night", "Revenue per room night by arrival month",
     [("Calc_RPRN", "usr")], [("arrival_month_start", "tmn")], "Line", [("color", "hotel", "nk")], False, ()),
    ("Monthly Cancellation Rate", "Cancellation rate by arrival month",
     [("Calc_CancelRate", "usr")], [("arrival_month_start", "tmn")], "Line", [("color", "hotel", "nk")], False, ()),
    ("Repeat Guests", "Repeat guests against first-time guests",
     [("hotel", "nk"), ("Calc_GuestType", "nk")],
     [("Calc_Share", "usr"), ("Calc_CancelRate", "usr"), ("Calc_LeadTime", "usr"), ("Calc_RPRN", "usr")], "Bar",
     [("color", "hotel", "nk")], True, ()),
]

FOOTER = ("Data: Antonio, Almeida & Nunes (2019), Hotel booking demand datasets, Data in Brief 22. "
          "119,209 bookings, arrivals July 2015 to August 2017. Analysis in Teradata SQL, validated against Python (36 checks).")

DASHBOARDS = [
    ("Overview", "Where do cancellations come from, and which channels bring the most valuable nights?",
     "Revenue counts only stays that happened. The data has no room count, so RevPAR cannot be shown; revenue per room night is the closest honest measure. Blue = City Hotel, orange = Resort Hotel. Channel charts leave out 5 bookings with no channel recorded.",
     [("KPI Bookings", 0, 10, 25, 17), ("KPI Cancellation Rate", 25, 10, 25, 17),
      ("KPI Revenue per Room Night", 50, 10, 25, 17), ("KPI Room Nights", 75, 10, 25, 17),
      ("Cancel Rate by Channel", 0, 27, 50, 61), ("Value by Channel", 50, 27, 50, 61)]),
    ("Cancellations", "Who cancels, how early, and does a deposit help?",
     "Non Refund bookings cancel almost every time in this data. Most are group blocks from tour operators, so treat it as a data question, not proof that deposits cause cancellations. Blue = City Hotel, orange = Resort Hotel.",
     [("Segment Trade-off", 0, 10, 50, 78), ("Lead Time and Deposit", 50, 10, 50, 44),
      ("When People Cancel", 50, 54, 50, 34)]),
    ("Season and Guests", "When are nights worth the most, and how do repeat guests behave?",
     "2016 is the only full year. Repeat guests are 2 to 4% of bookings but cancel far less and book mostly direct. Blue = City Hotel, orange = Resort Hotel.",
     [("Monthly Revenue per Room Night", 0, 10, 55, 39), ("Monthly Cancellation Rate", 0, 49, 55, 39),
      ("Repeat Guests", 55, 10, 45, 78)]),
]


def dashboard(name, title, note, zones):
    z = []
    next_id = [3]

    def zid():
        next_id[0] += 1
        return next_id[0]

    def box(x, y, w, h):
        return f"x='{x * 1000}' y='{y * 1000}' w='{w * 1000}' h='{h * 1000}'"

    z.append(f"<zone id='{zid()}' type-v2='text' {box(0, 0, 78, 10)}><formatted-text>"
             f"<run fontcolor='{INK}' fontname='{FONT_BOLD}' fontsize='16'>{escape(title)}</run></formatted-text></zone>")
    z.append(f"<zone id='{zid()}' type-v2='paramctrl' param='{PARAM}' mode='compact' {box(78, 0, 22, 10)} />")
    for sheet, x, y, w, h in zones:
        z.append(f"<zone id='{zid()}' name={quoteattr(sheet)} {box(x, y, w, h)} />")
    z.append(f"<zone id='{zid()}' type-v2='text' {box(0, 88, 100, 6)}><formatted-text>"
             f"<run fontcolor='{MUTED}' fontname='{FONT}' fontsize='11'>{escape(note)}</run></formatted-text></zone>")
    z.append(f"<zone id='{zid()}' type-v2='text' {box(0, 94, 100, 6)}><formatted-text>"
             f"<run fontcolor='{FAINT}' fontname='{FONT}' fontsize='9'>{escape(FOOTER)}</run></formatted-text></zone>")
    return f"""
    <dashboard name={quoteattr(name)}>
      <style />
      <size maxheight='768' maxwidth='1366' minheight='768' minwidth='1366' sizing-mode='fixed' />
      <zones>
        <zone id='1' type-v2='layout-basic' x='0' y='0' w='100000' h='100000'>
          {''.join(z)}
        </zone>
      </zones>
      <simple-id uuid='{uid()}' />
    </dashboard>"""


def main():
    with open(CSV, newline="", encoding="utf-8") as f:
        header = next(csv.reader(f))
    if header != list(TYPES):
        raise SystemExit(f"Columns in {CSV.name} differ from the workbook definition. Update TYPES first.")

    sheets = "".join(worksheet(*s) for s in SHEETS)
    dashboards = "".join(dashboard(*d) for d in DASHBOARDS)
    cards = ("<cards><edge name='left'><strip size='160'><card type='pages' /><card type='filters' />"
             "<card type='marks' /></strip></edge><edge name='top'><strip size='31'><card type='columns' /></strip>"
             "<strip size='31'><card type='rows' /></strip><strip size='31'><card type='title' /></strip></edge></cards>")
    windows = "".join(f"<window class='worksheet' name={quoteattr(s[0])}>{cards}<simple-id uuid='{uid()}' /></window>" for s in SHEETS)
    windows += "".join(
        f"<window class='dashboard'{' maximized=' + chr(39) + 'true' + chr(39) if d[0] == 'Overview' else ''} name={quoteattr(d[0])}><viewpoints>"
        + "".join(f"<viewpoint name={quoteattr(z[0])}><zoom type='{'fit-width' if z[0].startswith('KPI') else 'entire-view'}' /></viewpoint>"
              for z in sorted(d[3]))
        + f"</viewpoints><active id='-1' /><simple-id uuid='{uid()}' /></window>" for d in DASHBOARDS)
    xml = f"""<?xml version='1.0' encoding='utf-8' ?>
<workbook original-version='18.1' source-build='2026.3.0 (20263.26.1120.1648)' source-platform='win' version='18.1' xmlns:user='http://www.tableausoftware.com/xml/user'>
  <document-format-change-manifest>
    <ObjectModelEncapsulateLegacy />
    <ObjectModelTableType />
    <SchemaViewerObjectModel />
    <SheetIdentifierTracking />
    <WindowsPersistSimpleIdentifiers />
  </document-format-change-manifest>
  <preferences />
  <datasources>{datasource()}
  </datasources>
  <worksheets>{sheets}
  </worksheets>
  <dashboards>{dashboards}
  </dashboards>
  <windows source-height='30'>{windows}</windows>
</workbook>
"""
    OUT.write_text(xml, encoding="utf-8")
    print(f"Wrote {OUT}")

    # Packaged workbook (.twbx): a zip holding the workbook and its data, so it opens on any computer.
    # Inside the package the data source points at the CSV by a path relative to the package.
    packed = xml.replace(f"directory={quoteattr(TABLEAU_DIR.as_posix())}", "directory='Data/tableau'")
    assert packed != xml, "data source path not found"
    twbx = OUT.with_suffix(".twbx")
    with zipfile.ZipFile(twbx, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(OUT.name, packed)
        z.write(CSV, f"Data/tableau/{CSV.name}")
    print(f"Wrote {twbx}")


if __name__ == "__main__":
    main()
