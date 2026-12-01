"""Native XLSX/ODS interchange; no office suite required."""
from pathlib import Path
from .core import FIELDS

SHEET='Assessments'
META='_manifest'
INFO='README'
GUIDE=[['Depot profiles','Import only into the profile selected during export. Inherited sheet is reference-only. append adds, replace replaces matching common advice, inherit uses common advice, suppress hides matching common advice. Suppression and replacement require approved translations for normal lookup.'],['Digital Archive Knowledge Manager','Registration template'],['Reference columns','Do not edit columns A:I. Copy a whole row to add a second assessment; clear assessment_id and revision on the copy.'],['Editable columns','scope, version flags, language, comment, recommended_action, related_references, merge_mode, action, additional_targets.'],['Scope','all = all applicable versions; selected = tick applicable version columns using Ja or X.'],['Blank fields','Empty new rows are ignored. Existing text is not deleted by clearing a cell. Use retire to retire an entry.'],['Related references','Semicolon-separated catalogue keys; not automatic format identification.'],['Additional targets','Semicolon-separated keys of the same dataset. One assessment applies to all listed targets. For selected versions, each target must support them.'],['Languages','NO-BM = nb-NO; NO-NN = nn-NO. Edit only the exported language rows. Matching new rows with the same shared applicability are combined; existing rows share the assessment ID. Retire applies to the entire assessment.'],['Publication','Imported changes are drafts; never include identifiable extraction data.'],['Import','Save as XLSX or ODS, preview import, then explicitly apply. Do not modify _manifest.']]

def manifest_rows(m):
    return [[k,str(i),v[i:i+16000]] for k,v in m.items() for i in range(0,max(len(v),1),16000)]

def parse_manifest(rows):
    chunks={}
    for row in rows:
        if not any(row): continue
        k,i,v=(row+['']*3)[:3]; i=int(i)
        if i in chunks.setdefault(k,{}): raise ValueError('Duplicate manifest chunk')
        chunks[k][i]=v
    return {k:''.join(v for _,v in sorted(items.items())) for k,items in chunks.items()}

def write(path, rows, manifest, references=None, inherited=None):
    path=Path(path); path.parent.mkdir(parents=True,exist_ok=True)
    sheets={INFO:GUIDE,SHEET:[list(FIELDS)]+rows,'References':references or [['Reference','Description']],META:manifest_rows(manifest)}
    if inherited is not None: sheets['Inherited']=inherited
    if path.suffix.lower()=='.xlsx':
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill, Alignment
        from openpyxl.worksheet.datavalidation import DataValidation
        from openpyxl.utils import get_column_letter
        wb=Workbook(); wb.remove(wb.active)
        for name,data in sheets.items():
            ws=wb.create_sheet(name)
            # Direct indexing avoids repeatedly scanning all populated cells.
            for row_number,row in enumerate(data,1):
                for column,value in enumerate(row,1):
                    if isinstance(value,str) and len(value)>32767: raise ValueError('XLSX cell exceeds 32767 characters')
                    cell=ws.cell(row=row_number,column=column,value=value)
                    if isinstance(value,str): cell.data_type='s'
            if name==SHEET:
                ws.freeze_panes='D2'; ws.auto_filter.ref=ws.dimensions
                widths=[36,34,14,20,26,44,21,30,10,15,8,8,8,12,65,50,44,14,14,44]
                for i,w in enumerate(widths,1): ws.column_dimensions[get_column_letter(i)].width=w
                for cell in ws[1]:
                    cell.fill=PatternFill('solid',fgColor='244A65' if cell.column<10 else '245B83');cell.font=Font(bold=True,color='FFFFFF');cell.alignment=Alignment(wrap_text=True)
                for row in ws.iter_rows(min_row=2):
                    for cell in row:
                        cell.font=Font(color='1766A0' if cell.column>=10 else '37574A');cell.alignment=Alignment(vertical='top',wrap_text=cell.column in (15,16,17))
                for col,options in [('J','all,selected'),('K','Ja,Nei'),('L','Ja,Nei'),('M','Ja,Nei'),('R','append,replace,inherit,suppress'),('S','retire')]:
                    dv=DataValidation(type='list',formula1='"'+options+'"',allow_blank=True);dv.showErrorMessage=True;ws.add_data_validation(dv);dv.add(f'{col}2:{col}{max(ws.max_row+100,102)}')
            elif name=='Inherited':
                ws.freeze_panes='B2';ws.auto_filter.ref=ws.dimensions
                for col,w in zip('ABCDEFGH',(38,38,15,14,28,65,50,16)): ws.column_dimensions[col].width=w
                for cell in ws[1]: cell.fill=PatternFill('solid',fgColor='244A65');cell.font=Font(bold=True,color='FFFFFF')
                for row in ws.iter_rows(min_row=2):
                    for cell in row: cell.alignment=Alignment(wrap_text=True,vertical='top');cell.font=Font(color='37574A')
                ws.protection.sheet=True
            elif name=='References':
                ws.freeze_panes='C2';ws.auto_filter.ref=ws.dimensions
                for col,w in zip('ABCDEF',(38,16,30,75,75,45)): ws.column_dimensions[col].width=w
                for cell in ws[1]: cell.fill=PatternFill('solid',fgColor='244A65');cell.font=Font(bold=True,color='FFFFFF')
                for row in ws.iter_rows(min_row=2):
                    for cell in row: cell.alignment=Alignment(wrap_text=True,vertical='top');cell.font=Font(color='37574A')
            elif name==INFO:
                ws.column_dimensions['A'].width=30;ws.column_dimensions['B'].width=105
                for row in ws.iter_rows():
                    for cell in row: cell.alignment=Alignment(wrap_text=True,vertical='top')
                    row[0].font=Font(bold=True);ws.row_dimensions[row[0].row].height=32
        wb.active=1;wb[META].sheet_state='hidden';wb.save(path)
    elif path.suffix.lower()=='.ods':
        from odf.opendocument import OpenDocumentSpreadsheet
        from odf.table import Table, TableRow, TableCell, TableColumn
        from odf.text import P
        from odf.style import Style, TableCellProperties, TextProperties, TableColumnProperties
        doc=OpenDocumentSpreadsheet()
        def style(name,bg,fg,bold=False):
            st=Style(name=name,family='table-cell');st.addElement(TableCellProperties(backgroundcolor=bg,wrapoption='wrap',verticalalign='top'));st.addElement(TextProperties(color=fg,fontweight='bold' if bold else 'normal'));doc.automaticstyles.addElement(st);return st
        header=style('Header','#244A65','#FFFFFF',True); ref=style('Reference','#F2F5F3','#37574A'); editable=style('Editable','#F0F6FC','#1766A0')
        for name,data in sheets.items():
            table=Table(name=name)
            widths=[7,7,2.5,4,5,8,4,6,2,3,1.5,1.5,1.5,2,13,10,8,3,3,8] if name==SHEET else [8,3,6,15,15,10] if name=='References' else [7,7,3,3,5,13,10,3] if name=='Inherited' else [6,18,20]
            for i,w in enumerate(widths):
                st=Style(name=f'{name.strip("_")}Col{i}',family='table-column');st.addElement(TableColumnProperties(columnwidth=f'{w}cm'));doc.automaticstyles.addElement(st);table.addElement(TableColumn(stylename=st))
            for i,row in enumerate(data):
                tr=TableRow()
                for j,value in enumerate(row):
                    cell=TableCell(valuetype='string',stylename=header if i==0 else editable if name==SHEET and j>=9 else ref)
                    for line in str(value).split('\n'): cell.addElement(P(text=line))
                    tr.addElement(cell)
                table.addElement(tr)
            doc.spreadsheet.addElement(table)
        doc.save(str(path),addsuffix=False)
    else: raise ValueError('Use .xlsx or .ods')

def read(path):
    path=Path(path)
    if path.suffix.lower()=='.xlsx':
        from openpyxl import load_workbook
        wb=load_workbook(path,read_only=True,data_only=False)
        try:
            def sheet(name,width):
                ws=wb[name];ws.reset_dimensions(); out=[]
                for cells in ws.iter_rows():
                    if any(c.data_type=='f' for c in cells): raise ValueError('Formulas are not accepted')
                    values=['' if c.value is None else str(c.value) for c in cells]
                    if any(values[width:]): raise ValueError('Unexpected columns')
                    out.append((values+['']*width)[:width])
                return out
            rows=sheet(SHEET,len(FIELDS)); manifest=sheet(META,3)
        finally: wb.close()
    elif path.suffix.lower()=='.ods':
        from odf.opendocument import load
        from odf.table import Table, TableRow, TableCell
        from odf.text import P
        from odf import teletype
        doc=load(str(path)); tables={t.getAttribute('name'):t for t in doc.spreadsheet.getElementsByType(Table)}
        def sheet(name,width):
            out=[]
            for tr in tables[name].getElementsByType(TableRow):
                row=[]
                for c in tr.getElementsByType(TableCell):
                    if c.getAttribute('formula'): raise ValueError('Formulas are not accepted')
                    value='\n'.join(teletype.extractText(p) for p in c.getElementsByType(P))
                    if not value and c.getAttribute('valuetype') in ('float','boolean'): value=str(c.getAttribute('value') or c.getAttribute('booleanvalue') or '')
                    repeat=int(c.getAttribute('numbercolumnsrepeated') or 1)
                    if value and len(row)+repeat>width: raise ValueError('Unexpected columns')
                    row.extend([value]*min(repeat,max(width-len(row),0)))
                row=(row+['']*width)[:width]
                repeat=int(tr.getAttribute('numberrowsrepeated') or 1)
                if any(row):
                    if repeat>100000 or len(out)+repeat>1000000: raise ValueError('Too many repeated rows')
                    out.extend([row[:]]*repeat)
            return out
        rows=sheet(SHEET,len(FIELDS));manifest=sheet(META,3)
    else: raise ValueError('Use .xlsx or .ods')
    if not rows or tuple(rows[0])!=FIELDS: raise ValueError('Unexpected worksheet headers')
    return rows[1:],parse_manifest(manifest)
