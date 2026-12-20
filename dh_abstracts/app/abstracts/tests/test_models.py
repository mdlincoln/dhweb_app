from django.test import TestCase

from abstracts.models import (
    Organizer,
    ConferenceSeries,
    Conference,
    SeriesMembership,
    Work,
    Institution,
    Appellation,
    Author,
    Authorship,
    Keyword,
    Language,
    Topic,
    Affiliation,
    Country,
    CountryLabel,
    WorkType,
    FileImport,
    FileImportMessgaes,
    FileImportTries,
    License,
)
from abstracts.models.entities import _tei_validation_tree
from lxml.etree import XMLSyntaxError, DocumentInvalid


class AuthorModelTest(TestCase):
    def test_new_author_can_be_saved_before_appellations_exist(self):
        author = Author()

        author.save()

        self.assertIsNotNone(author.pk)
        self.assertEqual(author.appellations_index, "")


class ConferenceXMLImportTest(TestCase):
    fixtures = ["test.json"]

    def _valid_xml_with_header_extensions(self, extensions, tail_profile=True):
        return """<TEI xmlns=\"http://www.tei-c.org/ns/1.0\">
          <teiHeader>
            <fileDesc><titleStmt><title xml:lang=\"en\">T</title><author>
              <persName><surname>S</surname><forename>F</forename></persName>
            </author></titleStmt></fileDesc>
            {extensions}
            {profile}
          </teiHeader>
          <text xml:lang=\"en\"/>
        </TEI>""".format(
            extensions=extensions,
            profile=(
                "<profileDesc><textClass>"
                '<keywords n="category"><term>Paper</term></keywords>'
                '<keywords n="keywords"><term>keyword</term></keywords>'
                '<keywords n="topics"><term>topic</term></keywords>'
                "</textClass></profileDesc>"
                if tail_profile
                else "<encodingDesc/>"
            ),
        )

    @staticmethod
    def _header_elements(xml):
        return xml.xpath(
            "./tei:teiHeader/*", namespaces={"tei": "http://www.tei-c.org/ns/1.0"}
        )

    def test_validation_copy_accepts_legacy_header_extensions(self):
        from lxml import etree

        schema = etree.XMLSchema(etree.parse("abstracts/static/tei/schema/dh_tei.xsd"))
        cases = [
            ("<note>TEI namespace extension</note>", 2),
            ('<note xmlns="">No namespace extension</note>', 2),
            ('<ext:note xmlns:ext="urn:extension"><ext:child/></ext:note>', 2),
            ("<profileDesc/>", 2),
            ("<!-- comment --><?header extension?>", 2),
        ]
        for extension, expected_children in cases:
            with self.subTest(extension=extension):
                original = etree.fromstring(
                    self._valid_xml_with_header_extensions(extension).encode()
                )
                original_xml = etree.tostring(original)
                projected = _tei_validation_tree(original)
                schema.assertValid(projected)
                self.assertEqual(etree.tostring(original), original_xml)
                self.assertIsNot(original, projected)
                self.assertEqual(
                    len(self._header_elements(projected)),
                    expected_children,
                )

    def test_global_tei_element_is_left_for_schema_validation(self):
        from lxml import etree

        schema = etree.XMLSchema(etree.parse("abstracts/static/tei/schema/dh_tei.xsd"))
        valid_nested_tei = self._valid_xml_with_header_extensions("<note/>")
        for nested_tei, valid in ((valid_nested_tei, True), ("<TEI/>", False)):
            with self.subTest(valid=valid):
                original = etree.fromstring(
                    self._valid_xml_with_header_extensions(nested_tei).encode()
                )
                projected = _tei_validation_tree(original)
                self.assertEqual(len(self._header_elements(projected)), 3)
                self.assertEqual(schema.validate(projected), valid)

    def test_validation_copy_does_not_hide_invalid_header_content(self):
        from lxml import etree

        schema = etree.XMLSchema(etree.parse("abstracts/static/tei/schema/dh_tei.xsd"))
        for xml in (
            self._valid_xml_with_header_extensions("<note/>", tail_profile=False),
            self._valid_xml_with_header_extensions(
                "<note/> ", tail_profile=True
            ).replace("<note/> ", "<note/>unexpected"),
        ):
            with self.subTest(xml=xml):
                with self.assertRaises(DocumentInvalid):
                    schema.assertValid(
                        _tei_validation_tree(etree.fromstring(xml.encode()))
                    )

    def test_load_file(self):
        conference = Conference.objects.first()

        conference.import_xml_file("abstracts/static/tei/valid_tei/abstract_tei.xml")
        self.assertTrue(
            Work.objects.filter(title__icontains="Archivos digitales").exists()
        )
        created_work = Work.objects.filter(
            title__icontains="Archivos digitales"
        ).first()
        self.assertEqual(created_work.conference, conference)
        self.assertIn(Language.objects.get(code="es"), created_work.languages.all())
        self.assertTrue(Appellation.objects.filter(first_name="Maria Jose").exists())
        self.assertEqual(created_work.authorships.count(), 2)
        self.assertTrue(
            Institution.objects.filter(name="Universidad de los Andes").exists()
        )
        self.assertTrue(
            Institution.objects.filter(name="Fundación Histórica Neogranadina").exists()
        )
        self.assertTrue(Institution.objects.filter(name="Harvard University").exists())
        self.assertTrue(
            Affiliation.objects.filter(department="Departamento de Historia").exists()
        )
        self.assertTrue(
            Affiliation.objects.filter(
                department="Berkman Klein Center for Internet and Society"
            ).exists()
        )

    def test_bad_file(self):
        conference = Conference.objects.first()
        self.assertRaises(
            XMLSyntaxError,
            conference.import_xml_file,
            filepath="abstracts/static/tei/invalid_tei/bad_tei.xml",
        )

    def test_invalid_tei(self):
        conference = Conference.objects.first()
        self.assertRaises(
            DocumentInvalid,
            conference.import_xml_file,
            filepath="abstracts/static/tei/invalid_tei/abstract_tei2.xml",
        )


class ConferenceXMLDirectoryImportTest(TestCase):
    fixtures = ["test.json"]

    def test_load_directory(self):
        conference = Conference.objects.first()

        import_response = conference.import_xml_directory(
            "abstracts/static/tei/valid_tei"
        )
        self.assertTrue(
            Work.objects.filter(title__icontains="Archivos digitales").exists()
        )
        self.assertTrue(
            Work.objects.filter(
                title__icontains="The Index of Digital Humanities Conferences"
            ).exists()
        )
        self.assertGreater(len(import_response["successful_files"]), 0)
        self.assertEqual(len(import_response["failed_files"]), 0)

    def test_load_bad_directory(self):
        conference = Conference.objects.first()

        import_response = conference.import_xml_directory(
            "abstracts/static/tei/invalid_tei"
        )
        self.assertFalse(
            Work.objects.filter(title__icontains="Archivos digitales").exists()
        )
        self.assertFalse(
            Work.objects.filter(
                title__icontains="The Index of Digital Humanities Conferences"
            ).exists()
        )
        self.assertGreater(len(import_response["failed_files"]), 0)
        self.assertGreater(len(import_response["successful_files"]), 0)