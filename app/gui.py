"""Qt common knowledge workspace. All writes use the validated editor service."""
import json
from PySide6.QtCore import Qt, QAbstractTableModel, QModelIndex, QSortFilterProxyModel, QTimer
from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout,
    QHBoxLayout, QLabel, QComboBox, QLineEdit, QPushButton, QSplitter, QTableView,
    QTabWidget, QPlainTextEdit, QMessageBox, QHeaderView, QAbstractItemView,
    QDialog, QDialogButtonBox, QCheckBox, QFormLayout, QFileDialog)
from .browser import Browser, DATASETS, STATUS, short_key, reference_sort_key, approval_candidates as approvals
from . import core, editor, bundles
from .version import DISPLAY_VERSION

HEADERS = ('Referanse', 'Navn', 'Datasett', 'Versjon', 'Kategori', 'MIME', 'Tekster', 'Status')
LANGUAGES = {'nb-NO':'Bokmål (NO-BM)', 'nn-NO':'Nynorsk (NO-NN)'}
ERRORS = (OSError, ValueError, KeyError, TypeError)


def label_language(lang):
    return LANGUAGES.get(lang, lang)


def scope_label(a):
    return ('Alle relevante versjoner' if a['scope']=='all' else
            ', '.join(v.removeprefix('noark.5.') for v in a['applicable_versions']))


def translation_status(a, lang):
    if a['review_status']=='retired':
        return 'retired'
    t=a['translations'].get(lang)
    return t['review_status'] if t else 'missing'


def describe(a, lang):
    t=a['translations'].get(lang)
    lines=[f"{STATUS[translation_status(a,lang)]} | {label_language(lang)}",
           f"Vurderingsrevisjon: {a['revision']} | Tekstrevisjon: {t['revision'] if t else '–'}",
           f"Gjelder: {scope_label(a)}", f"Hovedreferanse: {a['reference']}",
           f"Andre mål: {', '.join(a['additional_targets']) or '–'}",
           f"Relaterte referanser: {', '.join(a['related_references']) or '–'}",
           f"ID: {a['id']}", '', 'Faglig vurdering:', t['comment'] if t else '',
           '', 'Anbefalt tiltak:', t['recommended_action'] if t else '']
    if not t: lines.append('Ingen tekst på valgt målform. Bruk Rediger for å legge til en oversettelse.')
    return '\n'.join(lines)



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
        e=self.entries[index.row()]; r=e.reference; key=r['reference']; short=short_key(key)
        values=(short,r['name'],DATASETS.get(r['dataset'],r['dataset']),r['version'] or ', '.join(v.removeprefix('noark.5.') for v in r['available_versions']),r['category'],r['mime'],len(e.translations(self.language)),', '.join(STATUS.get(s,s) for s in sorted(e.statuses(self.language))))
        if role==Qt.ItemDataRole.ToolTipRole: return key if index.column()==0 else str(values[index.column()])
        if role==Qt.ItemDataRole.UserRole and index.column()==0:
            return reference_sort_key(key)
        return values[index.column()]


class EditDialog(QDialog):
    """Edit one shared assessment with independent language tabs."""
    def __init__(self, parent, session, reference, assessment, language):
        super().__init__(parent)
        self.session=session; self.reference=reference; self.assessment=assessment
        self.saved_id=None; self.setWindowTitle('Rediger standardtekst' if assessment else 'Ny standardtekst')
        self.resize(820,660); layout=QVBoxLayout(self)
        r=core.ref_map(session.catalog)[reference]
        heading=QLabel(f'{short_key(reference)}  |  {r["name"]}'); heading.setWordWrap(True); layout.addWidget(heading)
        notice=QLabel('Felles datasett. Endret tekst lagres som utkast. Endring av virkeområde eller referanselenker krever ny godkjenning av alle aktive målformer.'); notice.setWordWrap(True); layout.addWidget(notice)
        a=assessment or {}; form=QFormLayout(); layout.addLayout(form)
        self.scope=QComboBox(); self.scope.addItem('Alle relevante versjoner','all'); self.scope.addItem('Valgte Noark-versjoner','selected'); self.scope.setCurrentIndex(self.scope.findData(a.get('scope','all'))); form.addRow('Virkeområde',self.scope)
        version_box=QWidget(); row=QHBoxLayout(version_box); row.setContentsMargins(0,0,0,0); self.versions={}
        for version in core.VERSION_IDS:
            c=QCheckBox(version.removeprefix('noark.5.')); c.setChecked(version in a.get('applicable_versions',[])); self.versions[version]=c; row.addWidget(c)
        row.addStretch(1); form.addRow('Noark-versjoner',version_box)
        self.targets=QLineEdit('; '.join(a.get('additional_targets',[]))); self.targets.setPlaceholderText('Fullstendige referanse-ID-er, skilt med semikolon'); form.addRow('Andre mål',self.targets)
        self.related=QLineEdit('; '.join(a.get('related_references',[]))); self.related.setPlaceholderText('Fullstendige referanse-ID-er, skilt med semikolon'); form.addRow('Relaterte referanser',self.related)
        self.targets.setToolTip('Samme datasett som hovedreferansen. Teksten gjelder også for disse referansene.')
        self.related.setToolTip('Henvisninger til andre referanser. Gir ikke teksten utvidet virkeområde.')
        self.scope.currentIndexChanged.connect(self._scope_changed); self._scope_changed()
        self.tabs=QTabWidget(); layout.addWidget(self.tabs,1); self.fields={}; self.initial_texts={}
        langs=list(dict.fromkeys([*core.DEFAULTS,*a.get('translations',{}),language]))
        for lang in langs:
            t=a.get('translations',{}).get(lang,{})
            panel=QWidget(); pl=QVBoxLayout(panel); pl.addWidget(QLabel(f"Status: {STATUS.get(t.get('review_status','missing'))}  |  Revisjon: {t.get('revision','–')}"))
            comment=QPlainTextEdit(); comment.setPlainText(t.get('comment','')); comment.setPlaceholderText('Skriv en gjenbrukbar faglig vurdering …')
            action=QPlainTextEdit(); action.setPlainText(t.get('recommended_action','')); action.setPlaceholderText('Skriv anbefalt tiltak …')
            for w in (comment,action): w.setReadOnly(t.get('review_status')=='retired')
            pl.addWidget(QLabel('Faglig vurdering')); pl.addWidget(comment,3); pl.addWidget(QLabel('Anbefalt tiltak')); pl.addWidget(action,2)
            self.fields[lang]=(comment,action); self.initial_texts[lang]=((comment.toPlainText(),action.toPlainText()),(t.get('comment',''),t.get('recommended_action',''))); self.tabs.addTab(panel,label_language(lang))
        self.tabs.setCurrentIndex(langs.index(language))
        self.buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        self.buttons.button(QDialogButtonBox.StandardButton.Save).setText('Lagre som utkast'); self.buttons.button(QDialogButtonBox.StandardButton.Cancel).setText('Avbryt')
        self.buttons.accepted.connect(self.save); self.buttons.rejected.connect(self.reject); layout.addWidget(self.buttons)
        self.original=self.payload()

    def _scope_changed(self,*_):
        available=core.ref_map(self.session.catalog)[self.reference]['available_versions']
        for version,check in self.versions.items(): check.setEnabled(self.scope.currentData()=='selected' and version in available)

    def payload(self):
        scope=self.scope.currentData()
        return dict(ident=self.assessment['id'] if self.assessment else None,
                    scope=scope,versions=[v for v,c in self.versions.items() if c.isChecked()] if scope=='selected' else [],
                    targets=[x.strip() for x in self.targets.text().split(';') if x.strip()],
                    related=[x.strip() for x in self.related.text().split(';') if x.strip()],
                    texts={lang:tuple(original if widget.toPlainText()==initial else widget.toPlainText() for widget,initial,original in zip(widgets,*self.initial_texts[lang])) for lang,widgets in self.fields.items()})

    def save(self):
        try:
            self.saved_id,_=self.session.edit(self.reference,**self.payload())
        except ERRORS as exc:
            QMessageBox.warning(self,'Kunne ikke lagre',str(exc)); return
        self.accept()

    def reject(self):
        if self.payload()!=self.original:
            choice=QMessageBox.question(self,'Ulagrede endringer','Forkaste endringene?',QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)
            if choice!=QMessageBox.StandardButton.Yes: return
        super().reject()


class HistoryDialog(QDialog):
    def __init__(self,parent,history):
        super().__init__(parent); self.resize(800,570); self.setWindowTitle('Revisjonshistorikk'); layout=QVBoxLayout(self)
        self.history=history; self.choice=QComboBox(); layout.addWidget(self.choice)
        self.details=QPlainTextEdit(); self.details.setReadOnly(True); layout.addWidget(self.details,1)
        for revision,source,a in history:
            self.choice.addItem(f"Vurdering r{a['revision']} | Datasett r{revision} | {source}")
        self.choice.currentIndexChanged.connect(self.show_version); self.show_version(0)
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Close); buttons.rejected.connect(self.reject); layout.addWidget(buttons)
    def show_version(self,index):
        if 0<=index<len(self.history):
            a=self.history[index][2]; self.details.setPlainText('\n\n'+'\n\n'.join(describe(a,lang) for lang in sorted(a['translations'])))


class ApprovalDialog(QDialog):
    def __init__(self,parent,items,lang):
        super().__init__(parent); self.resize(850,620); self.setWindowTitle('Godkjenn standardtekster lokalt'); layout=QVBoxLayout(self)
        notice=QLabel(f'{len(items)} unike tekster på {label_language(lang)}. Kontroller alle tekstene nedenfor. Godkjenning publiserer ikke data, men gjør tekstene tilgjengelige ved neste bygging av kunnskapspakken.'); notice.setWordWrap(True); layout.addWidget(notice)
        text=QPlainTextEdit(); text.setReadOnly(True); text.setPlainText('\n\n'+'\n\n'.join(f'{i}. {describe(a,lang)}' for i,(a,_) in enumerate(items,1))); layout.addWidget(text,1)
        confirm=QCheckBox('Jeg har gjennomgått tekstene og godkjenner de viste revisjonene.'); layout.addWidget(confirm)
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel); ok=buttons.button(QDialogButtonBox.StandardButton.Ok); ok.setText(f'Godkjenn ({len(items)})'); ok.setEnabled(False); buttons.button(QDialogButtonBox.StandardButton.Cancel).setText('Avbryt')
        confirm.toggled.connect(ok.setEnabled); buttons.accepted.connect(self.accept); buttons.rejected.connect(self.reject); layout.addWidget(buttons)


class Window(QMainWindow):
    def __init__(self,data):
        super().__init__(); self.data_path=data; self.session=editor.Session(data); self.browser=Browser(self.session.catalog,self.session.store)
        self.setWindowTitle('Digital Archive Knowledge Manager | '+DISPLAY_VERSION); self.resize(1400,850)
        root=QWidget(); self.setCentralWidget(root); layout=QVBoxLayout(root)
        layout.addWidget(QLabel('Felles kunnskapsbase (profile.common) – faglig vedlikehold'))
        bar=QHBoxLayout(); layout.addLayout(bar)
        self.dataset=QComboBox(); self.language=QComboBox(); self.status=QComboBox(); self.version=QComboBox(); self.query=QLineEdit(); self.query.setPlaceholderText('Søk etter referanse-ID eller navn …'); self.query.setClearButtonEnabled(True)
        for label,widget in [('Datasett',self.dataset),('Målform',self.language),('Status',self.status),('Noark-versjon',self.version)]:
            bar.addWidget(QLabel(label)); bar.addWidget(widget,1)
        self.status.addItem('Alle','all'); self.status.addItem('Med aktiv tekst','registered')
        for key,value in STATUS.items(): self.status.addItem(value,key)
        self.version.addItem('Alle','all')
        for v in core.VERSION_IDS: self.version.addItem(v.removeprefix('noark.5.'),v)
        search_bar=QHBoxLayout(); layout.addLayout(search_bar)
        self.search_mode=QComboBox(); self.search_mode.addItem('Referansesøk','reference'); self.search_mode.addItem('Fritekstsøk','fulltext')
        self.puid=QComboBox(); self.puid.addItem('Alle','all'); self.puid.addItem('fmt','fmt'); self.puid.addItem('x-fmt','x-fmt')
        search_bar.addWidget(self.search_mode); search_bar.addWidget(QLabel('PUID')); search_bar.addWidget(self.puid); search_bar.addWidget(self.query,1)
        refresh=QPushButton('Last på nytt'); search_bar.addWidget(refresh)
        self.export_button=QPushButton('Eksporter delsett …'); self.import_button=QPushButton('Importer delsett …'); search_bar.addWidget(self.export_button); search_bar.addWidget(self.import_button)
        self.export_button.clicked.connect(self.export_subset); self.import_button.clicked.connect(self.import_subset)
        split=QSplitter(Qt.Orientation.Vertical); layout.addWidget(split,1)
        self.table=QTableView(); self.model=TableModel(self); self.proxy=QSortFilterProxyModel(self); self.proxy.setSourceModel(self.model); self.proxy.setSortRole(Qt.ItemDataRole.UserRole); self.proxy.setSortCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive); self.table.setModel(self.proxy); self.table.setSortingEnabled(True); self.table.sortByColumn(0,Qt.SortOrder.AscendingOrder)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows); self.table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection); self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers); self.table.setAlternatingRowColors(True)
        header=self.table.horizontalHeader(); header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive); header.setStretchLastSection(False)
        for i,w in enumerate((245,280,155,95,115,160,65,135)): self.table.setColumnWidth(i,w)
        header.setSectionResizeMode(1,QHeaderView.ResizeMode.Stretch)
        split.addWidget(self.table); self.tabs=QTabWidget(); detail=QWidget(); dl=QVBoxLayout(detail); self.professional=QPlainTextEdit(); self.professional.setReadOnly(True)
        actions=QHBoxLayout(); dl.addLayout(actions); actions.addWidget(QLabel('Standardtekst')); self.assessment_choice=QComboBox(); actions.addWidget(self.assessment_choice,1)
        self.new_button=QPushButton('Ny'); self.edit_button=QPushButton('Rediger'); self.approve_button=QPushButton('Godkjenn tekst'); self.history_button=QPushButton('Historikk')
        for b in (self.new_button,self.edit_button,self.approve_button,self.history_button): actions.addWidget(b)
        dl.addWidget(self.professional,1); self.tabs.addTab(detail,'Faglige standardtekster'); self.reference=QPlainTextEdit(); self.reference.setReadOnly(True); self.tabs.addTab(self.reference,'Referansedata og kilder')
        split.addWidget(self.tabs); split.setSizes([430,360]); bottom=QHBoxLayout(); layout.addLayout(bottom); self.count=QLabel(); bottom.addWidget(self.count,1); self.bulk_button=QPushButton('Godkjenn viste tekster'); bottom.addWidget(self.bulk_button)
        self.bundle_button=QPushButton('Bygg kunnskapspakke …'); bottom.addWidget(self.bundle_button); self.bundle_button.clicked.connect(self.build_knowledge_bundle)
        self.timer=QTimer(self); self.timer.setSingleShot(True); self.timer.setInterval(160); self.timer.timeout.connect(self.update_table); self.query.textChanged.connect(lambda _:self.timer.start())
        self.populate_choices()
        for combo in (self.dataset,self.language,self.status,self.version,self.puid): combo.currentIndexChanged.connect(self.update_table)
        self.search_mode.currentIndexChanged.connect(self.change_search_mode)
        self.table.selectionModel().currentRowChanged.connect(self.show_detail); refresh.clicked.connect(self.reload)
        self.assessment_choice.currentIndexChanged.connect(self.show_assessment); self.new_button.clicked.connect(lambda:self.edit_text(True)); self.edit_button.clicked.connect(lambda:self.edit_text(False)); self.approve_button.clicked.connect(self.approve_one); self.bulk_button.clicked.connect(self.approve_visible); self.history_button.clicked.connect(self.show_history)
        self.update_table()

    def populate_choices(self):
        for combo, choices in ((self.dataset,[('Alle datasett','all'),*((DATASETS.get(k,k),k) for k in self.browser.datasets)]),(self.language,[(label_language(k),k) for k in self.browser.languages])):
            old=combo.currentData(); combo.blockSignals(True); combo.clear()
            for label,key in choices: combo.addItem(label,key)
            combo.setCurrentIndex(max(0,combo.findData(old))); combo.blockSignals(False)

    def selected_entry(self):
        index=self.proxy.mapToSource(self.table.currentIndex())
        return self.model.entries[index.row()] if index.isValid() else None

    def selected_key(self):
        e=self.selected_entry(); return e.reference['reference'] if e else None

    def current_assessment(self):
        return editor.record(self.session.store,self.assessment_choice.currentData())

    def update_table(self,*_, preferred_key=None, preferred_id=None):
        key=preferred_key or self.selected_key(); ident=preferred_id or self.assessment_choice.currentData(); lang=self.language.currentData(); self.timer.stop()
        entries=self.browser.select(self.dataset.currentData(),self.query.text(),lang,self.status.currentData(),self.version.currentData(),search_mode=self.search_mode.currentData(),puid=self.puid.currentData()); self.model.replace(entries,lang)
        self.count.setText(f'{len(entries)} av {len(self.browser.entries)} referanser | {self.browser.assessment_count} faglige vurderinger totalt | Revisjon {self.browser.store_revision}')
        candidates=approvals(entries,lang,self.status.currentData()); self.bulk_button.setText(f'Godkjenn viste tekster ({len(candidates)})'); self.bulk_button.setEnabled(bool(candidates))
        if entries:
            row=next((i for i,e in enumerate(entries) if e.reference['reference']==key),None)
            index=self.proxy.mapFromSource(self.model.index(row,0)) if row is not None else self.proxy.index(0,0)
            self.table.setCurrentIndex(index); self.show_detail(index,preferred_id=ident if row is not None else None)
        else:
            self.show_detail(QModelIndex())

    def change_search_mode(self,*_):
        self.query.setPlaceholderText('Søk etter referanse-ID eller navn …' if self.search_mode.currentData()=='reference' else 'Søk i referansedata og fagtekster på valgt målform …')
        self.update_table()

    def show_detail(self,index,*_,preferred_id=None):
        src=self.proxy.mapToSource(index); old=preferred_id or self.assessment_choice.currentData(); lang=self.language.currentData()
        self.assessment_choice.blockSignals(True); self.assessment_choice.clear()
        if not src.isValid():
            self.assessment_choice.blockSignals(False); self.reference.clear(); self.show_assessment(); return
        e=self.model.entries[src.row()]; r=e.reference
        # Include missing translations so users can add a second language to the same ID.
        wanted=self.status.currentData()
        records=sorted(e.assessments,key=lambda a: (0 if translation_status(a,lang)==wanted else 1 if translation_status(a,lang)!='missing' else 2))
        for i,a in enumerate(records,1):
            t=a['translations'].get(lang,{}); teaser=(t.get('comment') or t.get('recommended_action') or '').replace('\n',' ')[:55]
            self.assessment_choice.addItem(f"{i}. {STATUS[translation_status(a,lang)]} | {scope_label(a)} | {teaser}",a['id'])
        self.assessment_choice.setCurrentIndex(max(0,self.assessment_choice.findData(old))); self.assessment_choice.blockSignals(False); self.show_assessment()
        reference_blocks=[r['name'],r['reference'],f"Kategori: {r['category'] or '–'} | MIME: {r['mime'] or '–'} | Versjon: {r['version'] or '–'}",'Kilder:\n'+'\n'.join(r['sources'])]
        for version,definition in sorted(r['definitions'].items()):
            reference_blocks.append(f"{version} | {definition.get('name','')}\n{definition.get('description','')}\n"+json.dumps(definition.get('details',{}),ensure_ascii=False,indent=2))
        self.reference.setPlainText('\n\n'.join(reference_blocks))

    def show_assessment(self,*_):
        a=self.current_assessment(); e=self.selected_entry(); lang=self.language.currentData(); active=bool(a and a['review_status']!='retired')
        self.new_button.setEnabled(e is not None); self.edit_button.setEnabled(active); self.history_button.setEnabled(a is not None)
        t=a['translations'].get(lang) if a else None
        self.approve_button.setEnabled(bool(active and editor.has_text(t) and t['review_status'] in ('draft','reviewed')))
        if a: self.professional.setPlainText(describe(a,lang))
        elif e: self.professional.setPlainText('Ingen registrert standardtekst. Velg Ny for å opprette en.')
        else: self.professional.clear()

    def _refresh_session_view(self,key=None,ident=None):
        self.browser=Browser(self.session.catalog,self.session.store); self.populate_choices(); self.update_table(preferred_key=key,preferred_id=ident)

    def reload(self):
        try: new=editor.Session(self.data_path)
        except ERRORS as exc: QMessageBox.critical(self,'Kunne ikke laste',str(exc)); return
        self.session=new; self._refresh_session_view()

    def edit_text(self,new):
        e=self.selected_entry(); a=None if new else self.current_assessment()
        if not e or (not new and not a): return
        key=e.reference['reference']; primary=a['reference'] if a else key
        dialog=EditDialog(self,self.session,primary,a,self.language.currentData())
        if dialog.exec()==QDialog.DialogCode.Accepted:
            self._refresh_session_view(key,dialog.saved_id); self.statusBar().showMessage('Lagret lokalt. Ingen publisering.',5000)

    def approve_items(self,items):
        if not items: return
        lang=self.language.currentData(); key=self.selected_key(); ident=self.assessment_choice.currentData()
        if ApprovalDialog(self,items,lang).exec()!=QDialog.DialogCode.Accepted: return
        try: count=self.session.approve([(a['id'],lang,a['revision'],t['revision']) for a,t in items])
        except ERRORS as exc: QMessageBox.warning(self,'Kunne ikke godkjenne',str(exc)); return
        self._refresh_session_view(key,ident); self.statusBar().showMessage(f'{count} tekster godkjent lokalt. Ingen publisering.',7000)

    def approve_one(self):
        a=self.current_assessment(); lang=self.language.currentData(); t=a['translations'].get(lang) if a else None
        if a and a['review_status']!='retired' and editor.has_text(t) and t['review_status'] in ('draft','reviewed'): self.approve_items([(a,t)])

    def approve_visible(self):
        # Flush pending search text so the preview matches the current filters.
        self.update_table(); self.approve_items(approvals(self.model.entries,self.language.currentData(),self.status.currentData()))

    def export_subset(self):
        from .exchange_gui import ExportDialog
        # Flush pending search, but preserve multi-selection when the view is current.
        if self.timer.isActive(): self.update_table()
        visible=[e.reference['reference'] for e in self.model.entries]
        marked=[self.model.entries[self.proxy.mapToSource(i).row()].reference['reference'] for i in self.table.selectionModel().selectedRows()]
        dialog=ExportDialog(self,self.session,visible,marked,self.language.currentData(),self.status.currentData(),self.dataset.currentData())
        if dialog.exec()==QDialog.DialogCode.Accepted:
            self.statusBar().showMessage(f'Eksporterte {dialog.exported_count} rader til {dialog.saved_path.name}.',7000)

    def import_subset(self):
        from .exchange_gui import choose_import
        dialog=choose_import(self,self.session)
        if dialog is not None and dialog.exec()==QDialog.DialogCode.Accepted:
            self._refresh_session_view(); self.statusBar().showMessage(f'{dialog.applied_count} vurderinger importert lokalt. Ingen publisering.',7000)

    def build_knowledge_bundle(self):
        try:
            bundle=bundles.prepare_common(self.session)
            info=bundles.summary(bundle)
            folder=self.session.data.parent/'local'; folder.mkdir(parents=True,exist_ok=True)
            path,_=QFileDialog.getSaveFileName(self,'Lagre felles kunnskapspakke til DWM',str(folder/'knowledge-common.json'),'Kunnskapspakke (*.json)')
            if not path: return
            from pathlib import Path
            path=Path(path)
            if not path.suffix: path=path.with_suffix('.json')
            overwrite=path.exists()
            bundles.check_destination(path,bundle['profile'],(self.session.data/'catalog.json',self.session.data/'assessments.json'),overwrite=overwrite)
            langs='\n'.join(f'{label_language(lang)}: {n}' for lang,n in info['translations'].items()) or 'Ingen godkjente målformer.'
            msg=(f'Bygg kunnskapspakke for hele felles datasett (ikke bare viste referanser)?\n\n'
                 f'{info["references"]} referanser | {info["assessments"]} unike godkjente vurderinger\n'
                 f'{langs}\nDatasett-revisjon: {info["store_revision"]}\n\n'
                 'Utkast og tilbaketrukne tekster er ikke inkludert. Ingen publisering.\n'
                 f'Fil: {path}')
            if not info['assessments']: msg+='\n\nOBS: Pakken vil bare inneholde referansedata.'
            if overwrite: msg+='\n\nEksisterende felles kunnskapspakke erstattes.'
            if QMessageBox.question(self,'Bekreft kunnskapspakke',msg,QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes: return
            bundles.write_common(self.session,path,bundle,overwrite=overwrite)
            QMessageBox.information(self,'Kunnskapspakke lagret',f'{path}\n\nRevisjon: {info["bundle_revision"]}\n\nLast inn denne JSON-filen i DWM når integrasjonen er tilgjengelig.')
        except ERRORS as exc: QMessageBox.warning(self,'Kunne ikke bygge kunnskapspakke',str(exc))

    def show_history(self):
        a=self.current_assessment()
        if not a: return
        try: history=self.session.history(a['id'])
        except ERRORS as exc: QMessageBox.warning(self,'Kunne ikke lese historikk',str(exc)); return
        HistoryDialog(self,history).exec()


def launch(data):
    app=QApplication.instance() or QApplication([])
    try: window=Window(data)
    except ERRORS as exc: QMessageBox.critical(None,'DAKM – kunne ikke åpne datasett',str(exc)); return 1
    window.show(); return app.exec()
