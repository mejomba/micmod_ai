"""Keep Quick Packing labels and live language switching in sync with asset dictionaries."""
import json
import re
from pathlib import Path
from django.conf import settings
from django.test import SimpleTestCase
from order.models import PackingSepidarTransfer

class QuickPackingTranslationTests(SimpleTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        root = Path(settings.BASE_DIR)
        cls.template = (root / 'order/templates/order/packing/quick_packing_create.html').read_text(encoding='utf-8')
        cls.proposals = ''.join(
            (root / 'order/templates/order/packing' / name).read_text(encoding='utf-8')
            for name in ('proposal_row.html', 'proposals.html', 'proposal_audit.html')
        )
        cls.app_js = (root / 'assets/js/app.js').read_text(encoding='utf-8')
        cls.comments = (root / 'order/static/order/js/packing_comments.js').read_text(encoding='utf-8')
        cls.modal = (root / 'order/templates/order/packing/comment_modal.html').read_text(encoding='utf-8')
        cls.locales = {
            lang: json.loads((root / f'assets/lang/{lang}.json').read_text(encoding='utf-8'))
            for lang in ('fa', 'en')
        }

    def test_packing_data_keys_are_present_in_both_locales(self):
        keys = set(re.findall(r'data-key="([a-zA-Z][a-zA-Z0-9_-]*)"', self.template + self.proposals))
        keys.update(re.findall(r'data-(?:placeholder|title|aria)-key="([a-zA-Z][a-zA-Z0-9_-]*)"', self.template))
        keys.update(re.findall(r"\b(?:tr|fxText|packingVolumePhrase)\('([^']+)'", self.template))
        for prefix, choices in (
            ('packing_sepidar_status_', PackingSepidarTransfer.STATUS_CHOICES),
            ('packing_sepidar_type_', PackingSepidarTransfer.TYPE_CHOICES),
        ):
            keys.discard(prefix)
            keys.update(prefix + value for value, _ in choices)
        for lang, dictionary in self.locales.items():
            with self.subTest(lang=lang):
                missing = sorted(key for key in keys if key not in dictionary)
                self.assertFalse(missing, f'Missing {lang} Quick Packing translations: {missing}')

    def test_attachment_labels_and_errors_have_bilingual_fallbacks(self):
        keys = set(re.findall(r'pk_attachment_[a-z]+', self.comments + self.modal))
        keys.update(re.findall(r'pk_attachment_[a-z]+', self.template))
        self.assertIn('pk_attachment_cleanup', keys)
        for lang, labels in self.locales.items():
            with self.subTest(lang=lang):
                for key in keys:
                    self.assertTrue(labels[key].strip())
                    self.assertIn(f'{key}: "{labels[key]}"', self.template)

    def test_proposal_remaining_label_is_available_in_all_packing_locales(self):
        self.assertIn('data-key="packing_order_remaining"', self.proposals)
        for lang in ('fa', 'en', 'gr', 'it', 'ru', 'sp'):
            with self.subTest(lang=lang):
                path = Path(settings.BASE_DIR) / 'assets/lang' / f'{lang}.json'
                labels = json.loads(path.read_text(encoding='utf-8'))
                self.assertTrue(labels['packing_order_remaining'].strip())
                for key in ('pk_other_pending', 'pk_other_pending_empty'):
                    self.assertTrue(labels[key].strip())
                    self.assertIn(f'data-key="{key}"', self.proposals)
                self.assertNotEqual(labels['packing_order_remaining'], labels['pk_order_total'])

    def test_workflow_stages_translate_on_language_click_without_refresh(self):
        stage_labels = {
            'fa': ["پیش‌نویس","تحویل شرکت حمل","حمل","قبض انبار","تحویل اسناد","اظهار","ضمانتنامه","ترخیص","انبار","اتمام کار"],
            'en': ["Draft","Handover to Carrier","In Transit","Warehouse Receipt","Document Handover","Customs Declaration","Guarantee Letter","Customs Clearance","Warehouse","Completed"],
        }
        for lang, names in stage_labels.items():
            with self.subTest(lang=lang):
                for index, name in enumerate(names):
                    self.assertEqual(self.locales[lang][f'packing_workflow_stage_{index}'], name)
        self.assertIn('data-key="packing_workflow_stage_{{ forloop.counter0 }}"', self.template)
        self.assertIn("const packingStageKeys = Object.fromEntries(", self.template)
        self.assertIn("applyWorkflowStageLabels(root);", self.template)
        self.assertIn("applyWorkflowStageLabels(document, lang, false);", self.template)
        self.assertIn("document.addEventListener('click', function (event)", self.template)
        self.assertIn("packingTranslationLanguage = fallbackLang;", self.template)

    def test_dynamic_rows_and_language_switch_retranslate(self):
        self.assertIn('dason:language-changed', self.app_js)
        self.assertIn("document.addEventListener('dason:language-changed'", self.template)
        self.assertIn('applyDynamicTranslations(row);', self.template)
        self.assertIn('updatePackingTableLanguage();', self.template)
        self.assertIn('data-title-key="packing_remove_row"', self.template)
        self.assertIn("cache: 'no-cache'", self.template)
