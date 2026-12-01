import unittest
from app import core
import test_core


class NullablePronomTests(unittest.TestCase):
    setUp = test_core.RoundTrip.setUp
    tearDown = test_core.RoundTrip.tearDown

    def build_with(self, identifiers):
        path = self.p / 'signatures/fmt/354.json'
        source = core.read(path)
        source['identifiers'] = identifiers
        core.save(path, source)
        return core.ref_map(core.build_catalog(self.p, self.d, self.n))['pronom.format.fmt/354']

    def test_null_mime_and_valid_mime(self):
        result = self.build_with([
            {'identifierType':'PUID','identifierText':'fmt/354'},
            {'identifierType':'MIME','identifierText':None},
            {'identifierType':'MIME','identifierText':'application/pdf'},
            {'identifierType':'MIME'},
            {'identifierType':'MIME','identifierText':'  '},
            {'identifierType':'MIME','identifierText':'application/pdf'},
        ])
        self.assertEqual(result['mime'], 'application/pdf')

    def test_null_only_and_absent_identifiers(self):
        for ids in (None, [], [{'identifierType':'MIME','identifierText':None}]):
            with self.subTest(ids=ids):
                self.assertEqual(self.build_with(ids)['mime'], '')

    def test_malformed_identifier_has_source_context(self):
        with self.assertRaisesRegex(ValueError, r'354\.json: identifiers\[0\]\.identifierText'):
            self.build_with([{'identifierType':'MIME','identifierText':42}])

    def test_puid_mismatch_remains_error(self):
        with self.assertRaisesRegex(ValueError, 'PUID mismatch'):
            self.build_with([{'identifierType':'PUID','identifierText':'fmt/999'}])
