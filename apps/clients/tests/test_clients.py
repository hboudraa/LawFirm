from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from apps.audit.models import AuditLog
from apps.clients.models import Client, ClientType
from apps.clients.selectors import search_clients, visible_clients
from apps.core.testing import make_case_file, make_client, make_user


class ClientModelTests(TestCase):
    def test_numbers_are_sequential_and_unique(self):
        a, b = make_client(), make_client("بن", "عمر")
        self.assertEqual(a.number, "M-00001")
        self.assertEqual(b.number, "M-00002")

    def test_primary_key_is_uuid(self):
        self.assertEqual(len(str(make_client().pk)), 36)

    def test_person_requires_names(self):
        with self.assertRaises(ValidationError) as ctx:
            Client(client_type=ClientType.MALE).full_clean()
        self.assertIn("first_name", ctx.exception.message_dict)
        self.assertIn("last_name", ctx.exception.message_dict)

    def test_organization_requires_org_name(self):
        with self.assertRaises(ValidationError) as ctx:
            Client(client_type=ClientType.ORGANIZATION).full_clean()
        self.assertIn("org_name", ctx.exception.message_dict)

    def test_organization_display_name(self):
        c = Client.objects.create(client_type=ClientType.ORGANIZATION, org_name="شركة النور")
        self.assertEqual(c.display_name, "شركة النور")

    def test_id_number_requires_type(self):
        with self.assertRaises(ValidationError) as ctx:
            Client(client_type=ClientType.MALE, first_name="أ", last_name="ب", id_doc_number="123").full_clean()
        self.assertIn("id_doc_type", ctx.exception.message_dict)

    def test_search_by_name_number_phone(self):
        c = make_client(mobile_1="0550123456")
        make_client("بن", "عمر")
        qs = Client.objects.all()
        self.assertEqual(list(search_clients(qs, "0550123")), [c])
        self.assertEqual(list(search_clients(qs, c.number)), [c])
        self.assertEqual(search_clients(qs, "عمر").count(), 1)


class ClientViewTests(TestCase):
    def form_data(self, **extra):
        data = {"client_type": "male", "first_name": "أحمد", "last_name": "بن علي", "mobile_1": "0550000000"}
        data.update(extra)
        return data

    def test_secretary_creates_client_and_audit_logged(self):
        self.client.force_login(make_user("sec", "secretary"))
        r = self.client.post(reverse("clients:create"), self.form_data())
        self.assertEqual(r.status_code, 302)
        c = Client.objects.get()
        self.assertEqual(c.created_by.username, "sec")
        self.assertTrue(AuditLog.objects.filter(action="create", object_id=str(c.pk)).exists())

    def test_invalid_client_not_saved(self):
        self.client.force_login(make_user("sec", "secretary"))
        r = self.client.post(reverse("clients:create"), self.form_data(first_name=""))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Client.objects.count(), 0)

    def test_accountant_cannot_add_but_can_view(self):
        acc = make_user("acc", "accountant")
        self.client.force_login(acc)
        self.assertEqual(self.client.post(reverse("clients:create"), self.form_data()).status_code, 403)
        c = make_client()
        self.assertEqual(self.client.get(reverse("clients:detail", args=[c.pk])).status_code, 200)

    def test_user_without_role_blocked(self):
        self.client.force_login(make_user("none"))
        self.assertEqual(self.client.get(reverse("clients:list")).status_code, 403)

    def test_archive_toggle_never_deletes(self):
        c = make_client()
        self.client.force_login(make_user("lead", "lead_lawyer"))
        self.client.post(reverse("clients:archive", args=[c.pk]))
        c.refresh_from_db()
        self.assertTrue(c.is_archived)
        self.assertTrue(AuditLog.objects.filter(action="archive").exists())
        self.client.post(reverse("clients:archive", args=[c.pk]))
        c.refresh_from_db()
        self.assertFalse(c.is_archived)

    def test_secretary_cannot_archive(self):
        c = make_client()
        self.client.force_login(make_user("sec", "secretary"))
        self.assertEqual(self.client.post(reverse("clients:archive", args=[c.pk])).status_code, 403)

    def test_list_hides_archived_by_default(self):
        make_client(is_archived=True)
        visible = make_client("بن", "عمر")
        self.client.force_login(make_user("sec", "secretary"))
        r = self.client.get(reverse("clients:list"))
        self.assertEqual(list(r.context["object_list"]), [visible])
        r = self.client.get(reverse("clients:list") + "?archived=1")
        self.assertEqual(r.context["object_list"].count(), 1)

    def test_filter_by_type_and_wilaya(self):
        make_client(wilaya="05")  # Batna
        Client.objects.create(client_type=ClientType.ORGANIZATION, org_name="شركة", wilaya="16")  # Alger
        self.client.force_login(make_user("sec", "secretary"))
        r = self.client.get(reverse("clients:list") + "?type=organization")
        self.assertEqual(r.context["object_list"].count(), 1)
        r = self.client.get(reverse("clients:list") + "?wilaya=05")
        self.assertEqual(r.context["object_list"].count(), 1)

    def test_update_logs_changes(self):
        c = make_client()
        self.client.force_login(make_user("sec", "secretary"))
        r = self.client.post(reverse("clients:edit", args=[c.pk]), {**self.form_data(), "first_name": "محمد"})
        self.assertEqual(r.status_code, 302)
        log = AuditLog.objects.get(action="update", object_id=str(c.pk))
        self.assertIn("first_name", log.changes)

    def test_scoped_user_sees_only_clients_of_assigned_files(self):
        collab = make_user("col", "collaborator")
        mine, other = make_client("لي", "أنا"), make_client("له", "هو")
        make_case_file(mine, lead_lawyer=collab)
        make_case_file(other)
        self.assertEqual(list(visible_clients(collab)), [mine])
        self.client.force_login(collab)
        self.assertEqual(self.client.get(reverse("clients:detail", args=[other.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("clients:edit", args=[other.pk])).status_code, 403)  # لا صلاحية تعديل أصلاً

    def test_geo_endpoint_returns_dairas_and_communes(self):
        self.client.force_login(make_user("sec", "secretary"))
        r = self.client.get(reverse("clients:geo_wilaya") + "?wilaya=01")
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertTrue(len(data["dairas"]) > 0)
        self.assertTrue(len(data["communes"]) > 0)
        self.assertEqual(set(data["dairas"][0].keys()), {"code", "name"})

    def test_client_form_saves_geo_codes(self):
        self.client.force_login(make_user("sec", "secretary"))
        payload = self.form_data(wilaya="01", daira="0101", commune="0101")
        r = self.client.post(reverse("clients:create"), payload)
        self.assertEqual(r.status_code, 302)
        c = Client.objects.get()
        self.assertEqual(c.wilaya, "01")
        self.assertEqual(c.daira, "0101")
        self.assertEqual(c.commune, "0101")
        self.assertEqual(c.wilaya_name, "أدرار")

    def test_geo_choices_are_available_in_form_and_model(self):
        from apps.clients.forms import ClientForm

        form = ClientForm()
        for field, expected in (("wilaya", "06"), ("daira", "0601"), ("commune", "0601")):
            codes = {code for code, _ in form.fields[field].choices}
            self.assertGreater(len(codes), 1, f"{field} يجب أن يعرض خيارات")
            self.assertIn(expected, codes)
            model_codes = {code for code, _ in Client._meta.get_field(field).choices}
            self.assertIn(expected, model_codes)

    def test_client_form_saves_bejaia_geo_codes(self):
        """رموز ولاية/دائرة/بلدية بجاية (0601) تُقبل في الاستمارة وفي full_clean."""
        self.client.force_login(make_user("sec", "secretary"))
        payload = self.form_data(wilaya="06", daira="0601", commune="0601")
        r = self.client.post(reverse("clients:create"), payload)
        self.assertEqual(r.status_code, 302)
        c = Client.objects.get()
        self.assertEqual((c.wilaya, c.daira, c.commune), ("06", "0601", "0601"))
        self.assertEqual(c.wilaya_name, "بجاية")
        c.full_clean()

class PhoneNormalizationTests(TestCase):
    def test_phones_are_stored_without_separators(self):
        c = make_client(mobile_1="0550 12-34.56", phone_landline="(034) 12 34 56", mobile_2="+213 550 123 456")
        c.refresh_from_db()
        self.assertEqual((c.mobile_1, c.phone_landline, c.mobile_2), ("0550123456", "034123456", "+213550123456"))

    def test_search_finds_spaced_input(self):
        c = make_client(mobile_1="0550 12 34 56")
        self.assertEqual(list(search_clients(Client.objects.all(), "0550123456")), [c])

    def test_list_search_accepts_spaced_phone_term(self):
        c = make_client(mobile_1="0550123456")
        self.assertEqual(list(search_clients(Client.objects.all(), "0550 12 34 56")), [c])
