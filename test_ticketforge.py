import unittest
import uuid
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ticket_forge_cli import TicketForgeCLI


class TestRegister(unittest.TestCase):

    def test_register_success(self):
        cli = TicketForgeCLI()
        username = f"testuser_{uuid.uuid4().hex[:8]}"
        result = cli.register(username, "TestPass123!")
        self.assertIsNotNone(result)
        self.assertEqual(result['username'], username)

    def test_register_fail_short_password(self):
        cli = TicketForgeCLI()
        result = cli.register(f"user_{uuid.uuid4().hex[:6]}", "123")
        self.assertIsNone(result)


class TestLogin(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.username = f"logintest_{uuid.uuid4().hex[:8]}"
        cls.password = "TestPass123!"
        cli = TicketForgeCLI()
        cli.register(cls.username, cls.password)

    def test_login_success(self):
        cli = TicketForgeCLI()
        result = cli.login(self.username, self.password)
        self.assertTrue(result)
        self.assertEqual(cli.username, self.username)

    def test_login_fail(self):
        cli = TicketForgeCLI()
        result = cli.login(f"nonexistent_{uuid.uuid4().hex}", "wrongpass123!")
        self.assertFalse(result)


class TestCustomFields(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.username = f"fieldtest_{uuid.uuid4().hex[:8]}"
        cls.password = "TestPass123!"
        cli = TicketForgeCLI()
        cli.register(cls.username, cls.password)

    def setUp(self):
        self.cli = TicketForgeCLI()
        self.cli.login(self.username, self.password)
        self.field_name = f"field_{uuid.uuid4().hex[:6]}"

    def test_crud_custom_field(self):
        created = self.cli.create_custom_field(self.field_name, "Test Label")
        self.assertIsNotNone(created)
        self.assertEqual(created['name'], self.field_name)

        fields = self.cli.list_custom_fields()
        self.assertIsInstance(fields, list)

        updated = self.cli.update_custom_field(self.field_name, "Updated Label")
        self.assertIsNotNone(updated)
        self.assertEqual(updated['label'], "Updated Label")

        deleted = self.cli.delete_custom_field(self.field_name)
        self.assertTrue(deleted)


class TestTickets(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.username = f"tickettest_{uuid.uuid4().hex[:8]}"
        cls.password = "TestPass123!"
        cli = TicketForgeCLI()
        cli.register(cls.username, cls.password)

    def setUp(self):
        self.cli = TicketForgeCLI()
        self.cli.login(self.username, self.password)

    def test_crud_ticket(self):
        created = self.cli.create_ticket("Test Ticket", "Test Description")
        self.assertIsNotNone(created)
        ref = created['ref']

        tickets = self.cli.list_tickets()
        self.assertIsInstance(tickets, list)

        viewed = self.cli.view_ticket(ref)
        self.assertIsNotNone(viewed)
        self.assertEqual(viewed['ref'], ref)

        updated = self.cli.update_ticket(ref, title="Updated Title")
        self.assertIsNotNone(updated)
        self.assertEqual(updated['title'], "Updated Title")

        staged = self.cli.change_stage(ref, "In Progress")
        self.assertIsNotNone(staged)
        self.assertEqual(staged['stage'], "in_progress")


class TestLogout(unittest.TestCase):

    def test_logout(self):
        cli = TicketForgeCLI()
        username = f"logouttest_{uuid.uuid4().hex[:8]}"
        cli.register(username, "TestPass123!")
        cli.login(username, "TestPass123!")

        result = cli.logout()
        self.assertTrue(result)
        self.assertIsNone(cli.username)


if __name__ == '__main__':
    unittest.main(verbosity=2)
