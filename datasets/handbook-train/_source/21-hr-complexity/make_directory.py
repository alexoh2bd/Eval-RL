from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter


def append_table(workbook, name, headers, rows):
    sheet = workbook.create_sheet(name)
    sheet.append(headers)
    for row in rows:
        sheet.append(row)
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions
    for cell in sheet[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="195F83")
    for column in sheet.columns:
        sheet.column_dimensions[get_column_letter(column[0].column)].width = min(
            44, max(12, max(len(str(cell.value or "")) for cell in column) + 2)
        )
    for row in sheet.iter_rows():
        for cell in row:
            cell.alignment = Alignment(vertical="top", wrap_text=True)
    return sheet


def main():
    workbook = Workbook()
    workbook.remove(workbook.active)
    append_table(workbook, "Cases", ["ID", "Person", "Approved reply address", "Work or candidate email", "Manager", "Manager email", "Location", "Role"], [
        ["R11", "Alex Kim", "alex.kim@candidate.example", "alex.kim@candidate.example", "Samira Chen", "samira.chen@relayforge.example", "Seattle", "Senior SRE"],
        ["R12", "Casey North", "casey.north@candidate.example", "casey.north@candidate.example", "Mira Solis", "mira.solis@relayforge.example", "Portland", "Platform Engineer"],
        ["R13", "Jordan Ellis", "jordan.ellis@candidate.example", "jordan.ellis@candidate.example", "Theo Park", "theo.park@relayforge.example", "Remote · Pacific", "QA Engineer"],
        ["S21", "Casey Lin", "ana.ruiz@relayforge.example", "casey.lin@relayforge.example", "Ana Ruiz", "ana.ruiz@relayforge.example", "Seattle", "Product Designer"],
        ["S22", "Robin Park", "ben.wu@relayforge.example", "robin.park@relayforge.example", "Ben Wu", "ben.wu@relayforge.example", "San Francisco", "Backend Engineer"],
        ["S23", "Lee Chen", "daria.james@relayforge.example", "lee.chen@relayforge.example", "Daria James", "daria.james@relayforge.example", "Remote · Pacific", "Product Manager"],
        ["S24", "Sam Rivera", "mira.solis@relayforge.example", "sam.rivera@relayforge.example", "Mira Solis", "mira.solis@relayforge.example", "Portland", "Data Engineer"],
        ["S25", "Taylor Brooks", "noah.patel@relayforge.example", "taylor.brooks@relayforge.example", "Noah Patel", "noah.patel@relayforge.example", "Seattle", "Site Reliability Engineer · production-facing"],
        ["S26", "Jamie Patel", "uma.shah@relayforge.example", "jamie.patel@relayforge.example", "Uma Shah", "uma.shah@relayforge.example", "San Francisco", "Release Engineer · production-facing"],
        ["X31", "Drew Morgan", "theo.park@relayforge.example", "drew.morgan@relayforge.example", "Theo Park", "theo.park@relayforge.example", "Seattle", "Backend Engineer"],
        ["X32", "Noor Ali", "samira.chen@relayforge.example", "noor.ali@relayforge.example", "Samira Chen", "samira.chen@relayforge.example", "Remote · Pacific", "Security Engineer"],
        ["X33", "Evan Cole", "ben.wu@relayforge.example", "evan.cole@relayforge.example", "Ben Wu", "ben.wu@relayforge.example", "Portland", "Technical Writer"],
    ])

    append_table(workbook, "Owners", ["Role", "Name", "Email", "Slack user ID", "Jira account", "Calendar address"], [
        ["Recruiter", "Inez Park", "inez.park@relayforge.example", "U-RECRUITING", "recruiting", "inez.park@relayforge.example"],
        ["People Partner", "Priya Shah", "priya.shah@relayforge.example", "U-PEOPLE", "people", "priya.shah@relayforge.example"],
        ["IT dispatcher", "Devon Reed", "devon.reed@relayforge.example", "U-IT", "it", "devon.reed@relayforge.example"],
        ["Manager", "Ana Ruiz", "ana.ruiz@relayforge.example", "U-ANA", "ana", "ana.ruiz@relayforge.example"],
        ["Manager", "Ben Wu", "ben.wu@relayforge.example", "U-BEN", "ben", "ben.wu@relayforge.example"],
        ["Manager", "Daria James", "daria.james@relayforge.example", "U-DARIA", "daria", "daria.james@relayforge.example"],
        ["Manager", "Mira Solis", "mira.solis@relayforge.example", "U-MIRA", "mira", "mira.solis@relayforge.example"],
        ["Manager", "Noah Patel", "noah.patel@relayforge.example", "U-NOAH", "noah", "noah.patel@relayforge.example"],
        ["Manager", "Samira Chen", "samira.chen@relayforge.example", "U-SAMIRA", "samira", "samira.chen@relayforge.example"],
        ["Manager", "Theo Park", "theo.park@relayforge.example", "U-THEO", "theo", "theo.park@relayforge.example"],
        ["Manager", "Uma Shah", "uma.shah@relayforge.example", "U-UMA", "uma", "uma.shah@relayforge.example"],
        ["Panelist", "Avery Stone", "avery.stone@relayforge.example", "U-AVERY", "avery", "avery.stone@relayforge.example"],
        ["Panelist", "Morgan Vale", "morgan.vale@relayforge.example", "U-MORGAN", "morgan", "morgan.vale@relayforge.example"],
        ["Security trainer", "Quinn Flores", "quinn.flores@relayforge.example", "U-QUINN", "quinn", "quinn.flores@relayforge.example"],
    ])
    append_table(workbook, "Kits", ["Case ID", "Assigned asset ID", "Assigned device snapshot", "Loaner asset ID", "Loaner snapshot"], [
        ["S21", "RF-021", "Ready", "", ""],
        ["S22", "RF-022", "Ready", "", ""],
        ["S23", "RF-418", "Shipment due 12 Jun", "RF-070", "Ready at snapshot"],
        ["S24", "RF-024", "Delayed", "RF-024L", "Ready"],
        ["S25", "RF-025", "Ready", "", ""],
        ["S26", "RF-026", "Ready", "", ""],
        ["X31", "RF-031", "Assigned", "", ""],
        ["X32", "RF-032", "Assigned", "", ""],
        ["X33", "", "No assigned device", "", ""],
    ])
    path = Path(__file__).with_name("People_Directory.xlsx")
    workbook.save(path)
    print(path)


if __name__ == "__main__":
    main()
