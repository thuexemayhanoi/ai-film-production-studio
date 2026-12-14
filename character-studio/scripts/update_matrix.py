"""Append the CP05 companion sheet to a distinct copy of a real studio workbook."""
import argparse, csv
from pathlib import Path
from openpyxl import load_workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

def run(source, matrix, output):
    if source.resolve()==output.resolve() or output.exists(): raise ValueError('Use a new output workbook; never overwrite source')
    wb=load_workbook(source); old_names=wb.sheetnames[:]
    if 'CP05_CHARACTER' in old_names: raise ValueError('CP05 sheet already exists; no overwrite')
    with matrix.open(encoding='utf-8-sig',newline='') as f: rows=list(csv.reader(f))
    ws=wb.create_sheet('CP05_CHARACTER')
    for row in rows: ws.append(row)
    ws.freeze_panes='A2'; ws.auto_filter.ref=ws.dimensions; ws.sheet_view.showGridLines=False
    for cell in ws[1]: cell.fill=PatternFill('solid',fgColor='24344A');cell.font=Font(color='FFFFFF',bold=True);cell.alignment=Alignment(wrap_text=True)
    for row in ws.iter_rows(min_row=2):
        for cell in row: cell.alignment=Alignment(wrap_text=True,vertical='top')
        row[3].font=Font(color='15803D' if str(row[3].value).startswith('PASS') else 'B45309',bold=True)
    for i,w in enumerate((14,30,20,26,54,54,68),1): ws.column_dimensions[get_column_letter(i)].width=w
    for i in range(2,ws.max_row+1): ws.row_dimensions[i].height=45
    wb.save(output); check=load_workbook(output)
    assert check.sheetnames==old_names+['CP05_CHARACTER']
    original=load_workbook(source)
    for name in old_names:
        a,b=original[name],check[name]
        assert a.max_row==b.max_row and a.max_column==b.max_column
        for row in a.iter_rows():
            for c in row:
                d=b[c.coordinate]; assert c.value==d.value and c.style_id==d.style_id
    assert list(check['CP05_CHARACTER'].values)==[tuple(r) for r in rows]
    print('PASS: source cells/formulas/style IDs preserved; CP05 appended to a copy')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--source',type=Path,required=True);p.add_argument('--matrix',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();run(a.source,a.matrix,a.output)
