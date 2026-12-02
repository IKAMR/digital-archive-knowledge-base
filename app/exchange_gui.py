"""Qt dialogs for common subset interchange. Business logic lives in exchange.py."""
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QVBoxLayout, QHBoxLayout,
    QFormLayout, QLabel, QComboBox, QLineEdit, QPushButton, QCheckBox, QWidget,
    QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView, QSplitter,
    QPlainTextEdit, QFileDialog, QMessageBox)
from . import exchange
from .browser import DATASETS, STATUS

LABELS = {'new':'Ny', 'updated':'Endret', 'unchanged':'Uendret', 'retired':'Tilbaketrekking', 'conflict':'Konflikt', 'empty':'Tomme rader'}
FORMAT_FILTERS = {'xlsx':'Excel (*.xlsx)', 'ods':'LibreOffice (*.ods)', 'json':'DAKM JSON (*.json)'}
ERRORS = (OSError, ValueError, KeyError, TypeError)


def _combo(values, default=None):
    w=QComboBox()
    for text, value in values:
        w.addItem(text, value)
    if default is not None:
        w.setCurrentIndex(max(0, w.findData(default)))
    return w


class ExportDialog(QDialog):
    def __init__(self, parent, session, visible, marked, language, status, dataset='all'):
        super().__init__(parent)
        self.session=session; self.visible=tuple(visible); self.marked=tuple(marked)
        self.saved_path=None; self.exported_count=0
        self.setWindowTitle('Eksporter delsett'); self.resize(610,430)
        layout=QVBoxLayout(self)
        intro=QLabel('Velg hvilke referanser og standardtekster som skal eksporteres. Samme vurdering eksporteres bare én gang per valgt målform, også når den gjelder flere referanser.'); intro.setWordWrap(True); layout.addWidget(intro)
        form=QFormLayout(); layout.addLayout(form)
        self.selection=_combo([(f'Viste referanser ({len(self.visible)})','visible'), (f'Merkede referanser ({len(self.marked)})','marked'), ('Alle referanser i katalogen','all')])
        form.addRow('Referanseutvalg', self.selection)
        self.dataset=_combo([('Alle datasett','all'), *((DATASETS.get(k,k),k) for k in sorted({r['dataset'] for r in session.catalog['references']}))], dataset)
        form.addRow('Datasett', self.dataset)
        self.mode=_combo([('Kun registrerte fagtekster','professional'), ('Referanser med og uten tekst','existing'), ('Tom registreringsmal','empty')], 'professional')
        form.addRow('Innhold',self.mode)
        lang_names={'nb-NO':'Bokmål','nn-NO':'Nynorsk'}
        langs=list(dict.fromkeys([*exchange.core.DEFAULTS, *sorted({l for a in session.store['assessments'] for l in a['translations']})]))
        lang_panel=QWidget(); row=QHBoxLayout(lang_panel); row.setContentsMargins(0,0,0,0); self.languages={}
        for lang in langs:
            check=QCheckBox(lang_names.get(lang,lang)); check.setChecked(lang in exchange.core.DEFAULTS or lang==language); row.addWidget(check); self.languages[lang]=check
        row.addStretch(1); form.addRow('Målformer',lang_panel)
        self.status=_combo([('Alle statuser','all'),('Med aktiv tekst','registered'), *[(STATUS[k],k) for k in ('draft','reviewed','approved','missing')]], status if status in exchange.STATUSES else 'all')
        form.addRow('Tekststatus',self.status)
        self.format=_combo([('DAKM JSON (.json)','json'),('Excel (.xlsx)','xlsx'),('LibreOffice (.ods)','ods')]); form.addRow('Format',self.format)
        self.contributor=QLineEdit(); self.contributor.setPlaceholderText('Valgfri bidragsyter, f.eks. IKAMR eller IKAR'); self.contributor.setMaxLength(200); form.addRow('Bidragsyter', self.contributor)
        self.source=QLineEdit(); self.source.setPlaceholderText('Valgfri kildebeskrivelse uten personsensitive data'); self.source.setMaxLength(200); form.addRow('Kilde', self.source)
        self.summary=QLabel(); self.summary.setWordWrap(True); layout.addWidget(self.summary)
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel); self.save_button=buttons.button(QDialogButtonBox.StandardButton.Save); self.save_button.setText('Eksporter …'); buttons.button(QDialogButtonBox.StandardButton.Cancel).setText('Avbryt'); buttons.accepted.connect(self.save); buttons.rejected.connect(self.reject); layout.addWidget(buttons)
        for c in (self.selection,self.dataset,self.mode,self.status,self.format): c.currentIndexChanged.connect(self.refresh)
        for c in self.languages.values(): c.toggled.connect(self.refresh)
        self.refresh()

    def payload(self):
        selection=self.selection.currentData()
        return exchange.export_rows(self.session.catalog,self.session.store,dataset=self.dataset.currentData(),mode=self.mode.currentData(),
                references={'visible':self.visible,'marked':self.marked,'all':None}[selection],
                languages=[l for l,c in self.languages.items() if c.isChecked()],status=self.status.currentData(),
                contributor=self.contributor.text(),source=self.source.text())

    def refresh(self,*_):
        try:
            rows,_=self.payload(); ids={r[7] for r in rows if r[7] and (r[14].strip() or r[15].strip())}
            self.summary.setText(f'{len(rows)} registreringsrader | {len(ids)} unike vurderinger med tekst i utvalget.'); self.save_button.setEnabled(True)
        except ERRORS as exc:
            self.summary.setText(str(exc)); self.save_button.setEnabled(False)

    def save(self):
        try:
            self.session.assert_current(); rows,manifest=self.payload(); fmt=self.format.currentData()
            folder=self.session.data.parent/'exports'; folder.mkdir(parents=True,exist_ok=True)
            name=f'{self.dataset.currentData()}_{self.mode.currentData()}.{fmt}'
            path,_=QFileDialog.getSaveFileName(self,'Lagre utvekslingsfil',str(folder/name),FORMAT_FILTERS[fmt])
            if not path: return
            path=Path(path)
            if not path.suffix: path=path.with_suffix('.'+fmt)
            if path.suffix.lower()!='.'+fmt: raise ValueError('Filendelsen må samsvare med valgt format.')
            # Also cover the case where a suffix was appended after the file dialog.
            exists=path.exists()
            if exists and QMessageBox.question(self,'Overskriv eksport?',f'Erstatt {path.name}?',QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes: return
            self.session.assert_current(); exchange.write(path,self.session.catalog,rows,manifest,data=self.session.data,overwrite=exists)
        except Exception as exc:
            QMessageBox.warning(self,'Kunne ikke eksportere',str(exc)); return
        self.saved_path=path; self.exported_count=len(rows); self.accept()


def _scope_lines(a):
    scope='Alle relevante versjoner' if a['scope']=='all' else ', '.join(v.removeprefix('noark.5.') for v in a['applicable_versions'])
    return [f"Referanse: {a['reference']}",f"Virkeområde: {scope}",
            f"Andre mål: {', '.join(a['additional_targets']) or '–'}",
            f"Relaterte referanser: {', '.join(a['related_references']) or '–'}",
            f"Sammenslåingsmodus: {a['merge_mode']}"]


def _describe(a):
    if not a: return 'Ingen eksisterende vurdering.'
    lines=[f"ID: {a['id']}",f"Revisjon: {a['revision']} | {STATUS.get(a['review_status'],a['review_status'])}",*_scope_lines(a)]
    for lang,t in sorted(a['translations'].items()):
        lines.extend(['',f"{lang} | {STATUS.get(t['review_status'],t['review_status'])} | Revisjon {t['revision']}", 'Faglig vurdering:',t['comment'],'Anbefalt tiltak:',t['recommended_action']])
    return '\n'.join(lines)


def _incoming(item):
    i=item.incoming
    lines=[f"Kildens ID: {item.key}",f"Kilderevisjon: {i['revision'] or 'Ny registrering'}",*_scope_lines(i['shared'])]
    if i['retire']: lines.append('Handling: Trekk tilbake hele vurderingen.')
    for lang,(comment,action) in sorted(i['texts'].items()):
        lines.extend(['',lang,'Faglig vurdering:',comment,'Anbefalt tiltak:',action])
    return '\n'.join(lines)


class ImportDialog(QDialog):
    def __init__(self,parent,session,plan,path):
        super().__init__(parent); self.session=session; self.plan=plan; self.path=Path(path); self.applied_count=0
        self.setWindowTitle('Forhåndsvis import – felles kunnskapsbase'); self.resize(1150,760)
        layout=QVBoxLayout(self); info=QLabel(f'{self.path.name} | ' + ' | '.join(f'{LABELS.get(k,k)}: {v}' for k,v in sorted(plan.counts().items()))); info.setWordWrap(True); layout.addWidget(info)
        source=QLabel(f"Bidragsyter: {plan.manifest.get('contributor') or 'Ikke angitt'} | Kilde: {plan.manifest.get('source') or 'Ikke angitt'}"); source.setTextFormat(Qt.TextFormat.PlainText); source.setWordWrap(True); layout.addWidget(source)
        note=QLabel('Velg vurderingene som skal importeres. Nye og endrede tekster lagres som utkast. Konflikter og tilbaketrekking er ikke valgt automatisk. Kontroller begge tekster før eventuell eksplisitt overstyring.'); note.setWordWrap(True); layout.addWidget(note)
        toolbar=QHBoxLayout(); layout.addLayout(toolbar)
        mark=QPushButton('Merk nye og endrede'); clear=QPushButton('Fjern alle merker'); toolbar.addWidget(mark); toolbar.addWidget(clear); toolbar.addStretch(1)
        split=QSplitter(Qt.Orientation.Vertical); layout.addWidget(split,1)
        self.table=QTableWidget(len(plan.items),5); self.table.setHorizontalHeaderLabels(['Importer','Status','Referanse','Målformer','Merknad']); self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows); self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection); self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers); self.table.setAlternatingRowColors(True)
        h=self.table.horizontalHeader(); h.setSectionResizeMode(QHeaderView.ResizeMode.Interactive); h.setStretchLastSection(True)
        for i,w in enumerate((75,125,290,125,400)): self.table.setColumnWidth(i,w)
        self.checks=[]
        for row,item in enumerate(plan.items):
            check=QTableWidgetItem(); flags=Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
            if item.selectable: flags|=Qt.ItemFlag.ItemIsUserCheckable
            check.setFlags(flags); check.setCheckState(Qt.CheckState.Checked if item.status in ('new','updated') and item.selectable else Qt.CheckState.Unchecked); self.table.setItem(row,0,check); self.checks.append(check)
            for column,text in enumerate((LABELS[item.status],item.reference,', '.join(sorted(item.incoming['texts'])),item.reason),1):
                cell=QTableWidgetItem(text); cell.setToolTip(text); self.table.setItem(row,column,cell)
        split.addWidget(self.table)
        compare=QWidget(); boxes=QHBoxLayout(compare); self.before=QPlainTextEdit(); self.after=QPlainTextEdit()
        for label,widget in [('Eksisterende vurdering',self.before),('Innkommende forslag / resultat',self.after)]:
            panel=QWidget(); col=QVBoxLayout(panel); col.setContentsMargins(0,0,0,0); col.addWidget(QLabel(label)); widget.setReadOnly(True); col.addWidget(widget); boxes.addWidget(panel,1)
        split.addWidget(compare); split.setSizes([320,370])
        self.summary=QLabel(); layout.addWidget(self.summary)
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Apply | QDialogButtonBox.StandardButton.Cancel); self.apply_button=buttons.button(QDialogButtonBox.StandardButton.Apply); self.apply_button.setText('Importer valgte'); buttons.button(QDialogButtonBox.StandardButton.Cancel).setText('Avbryt'); self.apply_button.clicked.connect(self.apply); buttons.rejected.connect(self.reject); layout.addWidget(buttons)
        mark.clicked.connect(lambda:self.mark_regular(True)); clear.clicked.connect(lambda:self.mark_regular(False)); self.table.itemChanged.connect(self.update_summary); self.table.currentCellChanged.connect(self.show_item)
        if plan.items: self.table.setCurrentCell(0,1); self.show_item(0)
        self.update_summary()

    def mark_regular(self,checked):
        self.table.blockSignals(True)
        for item,check in zip(self.plan.items,self.checks):
            check.setCheckState(Qt.CheckState.Checked if checked and item.selectable and item.status in ('new','updated') else Qt.CheckState.Unchecked)
        self.table.blockSignals(False); self.update_summary()

    def selection(self):
        return [i for i,c in zip(self.plan.items,self.checks) if i.selectable and c.checkState()==Qt.CheckState.Checked]

    def update_summary(self,*_):
        selected=self.selection(); self.summary.setText(f'{len(selected)} valgt | {sum(i.status=="conflict" for i in selected)} konflikter | {sum(i.status=="retired" for i in selected)} tilbaketrekkinger.'); self.apply_button.setEnabled(bool(selected))

    def show_item(self,row,*_):
        if not 0<=row<len(self.plan.items): self.before.clear(); self.after.clear(); return
        item=self.plan.items[row]; self.before.setPlainText(_describe(item.before))
        incoming=_incoming(item)
        self.after.setPlainText((item.reason+'\n\n' if item.reason else '')+'Innkommende felt:\n'+incoming+'\n\n'+('Resultat ved import:\n'+_describe(item.after) if item.after else 'Ingen endring kan lagres for denne raden.'))

    def apply(self):
        selected=self.selection()
        if not selected: return
        conflicts=[i.key for i in selected if i.status=='conflict']; retired=sum(i.status=='retired' for i in selected)
        msg=f'Importer {len(selected)} valgte vurderinger lokalt? Nye og endrede tekster blir utkast.'
        if conflicts or retired: msg+=f'\n\nOBS: {len(conflicts)} konflikter overstyres med innkommende felt, {retired} vurderinger trekkes tilbake. Andre målformer beholdes med mindre felles virkeområde endres.'
        if QMessageBox.question(self,'Bekreft import',msg,QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes: return
        try: self.applied_count=self.plan.apply(self.session,[i.key for i in selected],accept_conflicts=conflicts)
        except ERRORS as exc: QMessageBox.warning(self,'Kunne ikke importere',str(exc)); return
        self.accept()


def choose_import(parent,session):
    folder=session.data.parent/'exports'
    path,_=QFileDialog.getOpenFileName(parent,'Velg DAKM-utvekslingsfil',str(folder),'DAKM utvekslingsfiler (*.xlsx *.ods *.json);;Excel (*.xlsx);;LibreOffice (*.ods);;DAKM JSON (*.json)')
    if not path: return None
    try:
        session.assert_current(); rows,manifest=exchange.read(path); plan=exchange.preview(session.catalog,session.store,rows,manifest)
    except Exception as exc:
        QMessageBox.warning(parent,'Kunne ikke lese importfil',str(exc)); return None
    return ImportDialog(parent,session,plan,path)
