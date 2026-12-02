"""Qt common knowledge browser. No persistence or publication operations."""
import json
from PySide6.QtCore import Qt, QAbstractTableModel, QModelIndex, QSortFilterProxyModel, QTimer
from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QComboBox, QLineEdit, QPushButton, QSplitter, QTableView, QTabWidget, QPlainTextEdit, QMessageBox, QHeaderView, QAbstractItemView)
from .browser import Browser, DATASETS, STATUS
from . import core

HEADERS = ('Referanse', 'Navn', 'Datasett', 'Versjon', 'Kategori', 'MIME', 'Tekster', 'Status')
LANGUAGES = {'nb-NO':'Bokmål (NO-BM)', 'nn-NO':'Nynorsk (NO-NN)'}

class TableModel(QAbstractTableModel):
    def __init__(self, parent=None):
        super().__init__(parent); self.entries=[]; self.language='nb-NO'
    def replace(self, entries, language):
        self.beginResetModel(); self.entries=entries; self.language=language; self.endResetModel()
    def rowCount(self, parent=QModelIndex()): return 0 if parent.isValid() else len(self.entries)
    def columnCount(self, parent=QModelIndex()): return 0 if parent.isValid() else len(HEADERS)
    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if orientation==Qt.Orientation.Horizontal and role==Qt.ItemDataRole.DisplayRole: return HEADERS[section]
    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or role not in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.ToolTipRole, Qt.ItemDataRole.UserRole): return None
        e=self.entries[index.row()]; r=e.reference
        key=r['reference']; short=key.removeprefix('pronom.format.').removeprefix('noark.5.meta.')
        values=(short,r['name'],DATASETS.get(r['dataset'],r['dataset']),r['version'] or ', '.join(v.removeprefix('noark.5.') for v in r['available_versions']),r['category'],r['mime'],len(e.translations(self.language)),', '.join(STATUS.get(s,s) for s in sorted(e.statuses(self.language))))
        if role==Qt.ItemDataRole.ToolTipRole and index.column()==0: return key
        return values[index.column()]

class Window(QMainWindow):
    def __init__(self, data):
        super().__init__(); self.data_path=data; self.browser=Browser.load(data)
        self.setWindowTitle('Digital Archive Knowledge Manager | v0.1.0-a6'); self.resize(1400,850)
        root=QWidget(); self.setCentralWidget(root); layout=QVBoxLayout(root)
        layout.addWidget(QLabel('Felles kunnskapsbase (profile.common) – skrivebeskyttet'))
        bar=QHBoxLayout(); layout.addLayout(bar)
        self.dataset=QComboBox(); self.language=QComboBox(); self.status=QComboBox(); self.version=QComboBox(); self.query=QLineEdit(); self.query.setPlaceholderText('Søk etter PUID, M-nummer, navn, tekst …'); self.query.setClearButtonEnabled(True)
        for label,widget in [('Datasett',self.dataset),('Målform',self.language),('Status',self.status),('Noark-versjon',self.version)]:
            bar.addWidget(QLabel(label)); bar.addWidget(widget)
        self.status.addItem('Alle','all'); self.status.addItem('Med aktiv tekst','registered')
        for key,value in STATUS.items(): self.status.addItem(value,key)
        self.version.addItem('Alle','all')
        for v in core.VERSION_IDS: self.version.addItem(v.removeprefix('noark.5.'),v)
        search_bar=QHBoxLayout(); layout.addLayout(search_bar); search_bar.addWidget(self.query,1); refresh=QPushButton('Last på nytt'); search_bar.addWidget(refresh)
        split=QSplitter(Qt.Orientation.Vertical); layout.addWidget(split,1)
        self.table=QTableView(); self.model=TableModel(self); self.proxy=QSortFilterProxyModel(self); self.proxy.setSourceModel(self.model); self.proxy.setSortRole(Qt.ItemDataRole.UserRole); self.proxy.setSortCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive); self.table.setModel(self.proxy); self.table.setSortingEnabled(True); self.table.sortByColumn(0,Qt.SortOrder.AscendingOrder)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows); self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection); self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers); self.table.setAlternatingRowColors(True)
        header=self.table.horizontalHeader(); header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive); header.setStretchLastSection(True)
        for i,w in enumerate((190,300,160,120,100,180,65,120)): self.table.setColumnWidth(i,w)
        split.addWidget(self.table); self.tabs=QTabWidget(); self.professional=QPlainTextEdit(); self.reference=QPlainTextEdit()
        for name,widget in [('Faglige standardtekster',self.professional),('Referansedata og kilder',self.reference)]: widget.setReadOnly(True); self.tabs.addTab(widget,name)
        split.addWidget(self.tabs); split.setSizes([470,300]); self.count=QLabel(); layout.addWidget(self.count)
        self.timer=QTimer(self); self.timer.setSingleShot(True); self.timer.setInterval(160); self.timer.timeout.connect(self.update_table); self.query.textChanged.connect(lambda _:self.timer.start())
        self.populate_choices()
        for combo in (self.dataset,self.language,self.status,self.version): combo.currentIndexChanged.connect(self.update_table)
        self.table.selectionModel().currentRowChanged.connect(self.show_detail); refresh.clicked.connect(self.reload); self.update_table()

    def populate_choices(self):
        for combo, choices in ((self.dataset,[('Alle datasett','all'),*((DATASETS.get(k,k),k) for k in self.browser.datasets)]),(self.language,[(LANGUAGES.get(k,k),k) for k in self.browser.languages])):
            old=combo.currentData(); combo.blockSignals(True); combo.clear()
            for label,key in choices: combo.addItem(label,key)
            combo.setCurrentIndex(max(0,combo.findData(old))); combo.blockSignals(False)

    def selected_key(self):
        index=self.proxy.mapToSource(self.table.currentIndex())
        return self.model.entries[index.row()].reference['reference'] if index.isValid() else None

    def update_table(self, *_):
        key=self.selected_key(); lang=self.language.currentData(); entries=self.browser.select(self.dataset.currentData(),self.query.text(),lang,self.status.currentData(),self.version.currentData()); self.model.replace(entries,lang)
        self.count.setText(f'{len(entries)} av {len(self.browser.entries)} referanser | {self.browser.assessment_count} faglige vurderinger totalt | Revisjon {self.browser.store_revision}')
        self.professional.clear(); self.reference.clear()
        if entries:
            row=next((i for i,e in enumerate(entries) if e.reference['reference']==key),None)
            index=self.proxy.mapFromSource(self.model.index(row,0)) if row is not None else self.proxy.index(0,0)
            self.table.setCurrentIndex(index); self.show_detail(index)

    def show_detail(self,index,*_):
        src=self.proxy.mapToSource(index)
        if not src.isValid(): self.professional.clear(); self.reference.clear(); return
        e=self.model.entries[src.row()]; r=e.reference; lang=self.language.currentData(); blocks=[r['reference']+' | '+r['name'],LANGUAGES.get(lang,lang)]
        for a,t in e.translations(lang):
            status='retired' if a['review_status']=='retired' else t['review_status']
            blocks.append('\n'.join([f"{STATUS.get(status,status)} | {a['id']}",f"Vurderingsrevisjon: {a['revision']} | Tekstrevisjon: {t['revision']}",f"Gjelder: {'Alle relevante versjoner' if a['scope']=='all' else ', '.join(a['applicable_versions'])}",f"Hovedreferanse: {a['reference']}",f"Andre mål: {', '.join(a.get('additional_targets',[])) or '–'}",f"Relaterte referanser: {', '.join(a.get('related_references',[])) or '–'}",'Faglig vurdering:',t.get('comment',''),'Anbefalt tiltak:',t.get('recommended_action','')]))
        if len(blocks)==2: blocks.append('Ingen standardtekst på valgt målform. Ingen automatisk språkreserve.')
        self.professional.setPlainText('\n\n'.join(blocks))
        reference_blocks=[r['name'],r['reference'],f"Kategori: {r['category'] or '–'} | MIME: {r['mime'] or '–'} | Versjon: {r['version'] or '–'}",'Kilder:\n'+'\n'.join(r['sources'])]
        for version,definition in sorted(r['definitions'].items()):
            reference_blocks.append(f"{version} | {definition.get('name','')}\n{definition.get('description','')}\n"+json.dumps(definition.get('details',{}),ensure_ascii=False,indent=2))
        self.reference.setPlainText('\n\n'.join(reference_blocks))

    def reload(self):
        try: new=Browser.load(self.data_path)
        except (OSError,ValueError,KeyError,TypeError) as exc: QMessageBox.critical(self,'Kunne ikke laste',str(exc)); return
        self.browser=new; self.populate_choices(); self.update_table()

def launch(data):
    app=QApplication.instance() or QApplication([])
    try: window=Window(data)
    except (OSError,ValueError,KeyError,TypeError) as exc: QMessageBox.critical(None,'DAKM – kunne ikke åpne datasett',str(exc)); return 1
    window.show(); return app.exec()
