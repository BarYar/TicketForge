import requests
import base64
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

class Colors:
    HEADER = '\033[95m'
    BLUE = '\033[94m'
    CYAN = '\033[96m'
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    RED = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'

BASE_URL = "https://integrations-assignment-ticketforge.vercel.app/api/tforge"

STAGES = {
    'open': 'Open',
    'in_progress': 'In Progress',
    'review': 'Review',
    'closed': 'Closed'
}


class TicketForgeCLI:
    def __init__(self):
        self.username = None
        self.password = None
        self.auth_header = None
        self.tickets_cursor = None
        self.tickets_has_more = False
        self.last_command_was_list = False

    @staticmethod
    def _get_auth_header(username, password):
        credentials = f"{username}:{password}"
        encoded = base64.b64encode(credentials.encode()).decode()
        return {"Authorization": f"Basic {encoded}"}

    @staticmethod
    def _print_success(msg):
        print(f"{Colors.GREEN}✓ {msg}{Colors.ENDC}")

    @staticmethod
    def _print_error(msg):
        print(f"{Colors.RED}✗ {msg}{Colors.ENDC}")

    @staticmethod
    def _print_info(msg):
        print(f"{Colors.CYAN}ℹ {msg}{Colors.ENDC}")

    def _require_auth(self):
        if not self.auth_header:
            self._print_error("Please login first")
            return False
        return True

    def _get_field_by_name(self, name):
        fields = self._fetch_all_fields()
        if not fields:
            self._print_error("No custom fields found")
            return None
        field = next((f for f in fields if f['name'] == name), None)
        if not field:
            self._print_error(f"Field '{name}' not found")
            return None
        return field

    def _get_ticket(self, ref):
        if not self.auth_header:
            return None
        url = f"{BASE_URL}/workitem/{ref}?view=deep"
        response = requests.get(url, headers=self.auth_header, verify=False)
        data = response.json()
        if "err" in data:
            return None
        return data['workitem']

    def _print_ticket_extras(self, workitem):
        if workitem.get('dependsOn'):
            print(f"  Depends On: {', '.join(workitem['dependsOn'])}")
        if workitem.get('customFields'):
            print(f"  Custom Fields:")
            for k, v in workitem['customFields'].items():
                print(f"    {k}: {v}")

    def _fetch_all_fields(self):
        if not self.auth_header:
            return []
        url = f"{BASE_URL}/custom-fields"
        response = requests.get(url, headers=self.auth_header, verify=False)
        return response.json().get('customFields', [])

    @staticmethod
    def _parse_stage(stage_input):
        stage_lower = stage_input.lower().replace(' ', '_')
        if stage_lower in STAGES:
            return stage_lower
        for key, display in STAGES.items():
            if display.lower() == stage_input.lower():
                return key
        return None

    def _print_help(self):
        if self.username:
            print(f"""
{Colors.BOLD}User:{Colors.ENDC}
  {Colors.GREEN}logout{Colors.ENDC}     - Logout

{Colors.BOLD}Tickets:{Colors.ENDC}
  {Colors.GREEN}list{Colors.ENDC}       - List tickets ('list more' for next page)
  {Colors.GREEN}create{Colors.ENDC}     - Create ticket
  {Colors.GREEN}view{Colors.ENDC}       - View ticket
  {Colors.GREEN}update{Colors.ENDC}     - Update ticket
  {Colors.GREEN}stage{Colors.ENDC}      - Change stage

{Colors.BOLD}Custom Fields:{Colors.ENDC}
  {Colors.GREEN}fields{Colors.ENDC}     - List all fields
  {Colors.GREEN}addfield{Colors.ENDC}   - Create field
  {Colors.GREEN}editfield{Colors.ENDC}  - Update field
  {Colors.GREEN}delfield{Colors.ENDC}   - Delete field

{Colors.BOLD}Other:{Colors.ENDC}
  {Colors.GREEN}help{Colors.ENDC}       - Show commands
  {Colors.GREEN}exit{Colors.ENDC}       - Exit
""")
        else:
            print(f"""
{Colors.BOLD}Commands:{Colors.ENDC}
  {Colors.GREEN}register{Colors.ENDC}   - Register new account
  {Colors.GREEN}login{Colors.ENDC}      - Login
  {Colors.GREEN}help{Colors.ENDC}       - Show commands
  {Colors.GREEN}exit{Colors.ENDC}       - Exit
""")

    # User:
    def register(self, username, password):
        url = f"{BASE_URL}/user/register"
        response = requests.post(url, json={"username": username, "password": password}, verify=False)
        data = response.json()

        if "err" in data:
            self._print_error(f"Registration failed: {data.get('message', 'Unknown error')}")
            return None

        self._print_success(f"User '{data['user']['username']}' registered successfully!")
        return data['user']

    def login(self, username, password):
        temp_auth = self._get_auth_header(username, password)
        url = f"{BASE_URL}/workitems/mine"

        response = requests.get(url, headers=temp_auth, verify=False)

        if response.status_code == 401:
            self._print_error("Login failed: Invalid credentials")
            return False

        self.username = username
        self.password = password
        self.auth_header = temp_auth

        self._print_success(f"Logged in as {Colors.BOLD}{username}{Colors.ENDC}")
        self._print_help()
        return True

    def logout(self):
        if not self.username:
            self._print_info("Not logged in")
            return False

        old_username = self.username
        self.username = None
        self.password = None
        self.auth_header = None
        self.tickets_cursor = None
        self.tickets_has_more = False
        self.last_command_was_list = False
        self._print_success(f"Logged out from {Colors.BOLD}{old_username}{Colors.ENDC}")
        return True

    def _reset_pagination(self):
        self.tickets_cursor = None
        self.tickets_has_more = False
        self.last_command_was_list = False

    # Tickets:
    def list_tickets(self, use_cursor=False):
        if not self._require_auth():
            return None

        url = f"{BASE_URL}/workitems/mine"
        if use_cursor and self.tickets_cursor:
            url += f"?cursor={self.tickets_cursor}"

        response = requests.get(url, headers=self.auth_header, verify=False)
        data = response.json()

        workitems = data.get('workitems', [])
        pagination = data.get('pagination', {})
        self.tickets_has_more = pagination.get('hasMore', False)
        self.tickets_cursor = pagination.get('nextCursor') if self.tickets_has_more else None

        if not workitems:
            self._print_info("No tickets found")
            return []

        print(f"\n{Colors.BOLD}{Colors.HEADER}Your Tickets{Colors.ENDC}\n")
        for item in workitems:
            stage_color = {'open': Colors.BLUE, 'in_progress': Colors.YELLOW,
                           'review': Colors.CYAN, 'closed': Colors.GREEN}.get(item['stage'], Colors.ENDC)
            print(f"{Colors.BOLD}[{item['ref']}]{Colors.ENDC} {item['title']}")
            print(f"  Stage: {stage_color}{STAGES.get(item['stage'], item['stage'])}{Colors.ENDC}")
            print()

        if self.tickets_has_more:
            print(f"{Colors.CYAN}More tickets available. Use 'list more' to see next page.{Colors.ENDC}\n")

        return workitems

    def create_ticket(self, title, description, depends_on=None, custom_fields=None):
        if not self._require_auth():
            return None

        url = f"{BASE_URL}/workitem/publish"
        payload = {"title": title, "description": description, "dependsOn": depends_on, "customFields": custom_fields or {}}

        response = requests.post(url, json=payload, headers=self.auth_header, verify=False)
        data = response.json()

        if "err" in data:
            self._print_error(f"Failed to create ticket: {data.get('message', 'Unknown error')}")
            return None

        workitem = data['workitem']
        self._print_success(f"Ticket created: {Colors.BOLD}{workitem['ref']}{Colors.ENDC}")
        print(f"  Title: {workitem['title']}")
        print(f"  Stage: {STAGES.get(workitem['stage'], workitem['stage'])}")
        self._print_ticket_extras(workitem)
        return workitem

    def view_ticket(self, ref):
        if not self._require_auth():
            return None

        workitem = self._get_ticket(ref)
        if not workitem:
            self._print_error("Ticket not found")
            return None

        stage_color = {'open': Colors.BLUE, 'in_progress': Colors.YELLOW,
                       'review': Colors.CYAN, 'closed': Colors.GREEN}.get(workitem['stage'], Colors.ENDC)

        print(f"\n{Colors.BOLD}{Colors.HEADER}Ticket {workitem['ref']}{Colors.ENDC}")
        print(f"  Title: {workitem['title']}")
        print(f"  Description: {workitem['description']}")
        print(f"  Stage: {stage_color}{STAGES.get(workitem['stage'], workitem['stage'])}{Colors.ENDC}")
        print(f"  Created: {workitem['created']}")
        self._print_ticket_extras(workitem)
        if workitem.get('owner'):
            print(f"  Owner: {workitem['owner']['username']}")
        return workitem

    def update_ticket(self, ref, title=None, description=None, stage=None, depends_on=None, custom_fields=None):
        if not self._require_auth():
            return None

        current = self._get_ticket(ref)
        if not current:
            self._print_error("Ticket not found")
            return None

        url = f"{BASE_URL}/workitem/{ref}"
        payload = {
            "title": title or current['title'],
            "description": description or current['description'],
            "stage": stage or current['stage'],
            "dependsOn": depends_on if depends_on is not None else current.get('dependsOn'),
            "customFields": custom_fields if custom_fields is not None else current.get('customFields', {})
        }

        response = requests.put(url, json=payload, headers=self.auth_header, verify=False)
        data = response.json()

        if "err" in data:
            self._print_error(f"Failed to update: {data.get('message', 'Unknown error')}")
            return None

        self._print_success(f"Ticket {Colors.BOLD}{data['workitem']['ref']}{Colors.ENDC} updated")
        return data['workitem']

    def change_stage(self, ref, stage):
        api_stage = self._parse_stage(stage)
        if not api_stage:
            self._print_error(f"Invalid stage. Choose: Open, In Progress, Review, Closed")
            return None
        return self.update_ticket(ref, stage=api_stage)

    # Custom Fields:
    def list_custom_fields(self):
        if not self._require_auth():
            return None

        fields = self._fetch_all_fields()
        if not fields:
            self._print_info("No custom fields defined")
            return []

        print(f"\n{Colors.BOLD}Custom Fields{Colors.ENDC}")
        for field in fields:
            print(f"  {field['name']} - {field['label']}")
        print()

        return fields

    def create_custom_field(self, name, label):
        if not self._require_auth():
            return None

        url = f"{BASE_URL}/custom-fields"
        response = requests.post(url, json={"name": name, "label": label}, headers=self.auth_header, verify=False)
        data = response.json()

        if "err" in data:
            self._print_error(f"Failed: {data.get('message', 'Unknown error')}")
            return None

        field = data['customField']
        self._print_success(f"Custom field created: {Colors.BOLD}{field['name']}{Colors.ENDC}")
        return field

    def update_custom_field(self, name, label):
        if not self._require_auth():
            return None

        field = self._get_field_by_name(name)
        if not field:
            return None

        url = f"{BASE_URL}/custom-fields/{field['id']}"
        response = requests.put(url, json={"label": label}, headers=self.auth_header, verify=False)
        data = response.json()

        if "err" in data:
            self._print_error(f"Failed: {data.get('message', 'Unknown error')}")
            return None

        self._print_success(f"Custom field updated: {Colors.BOLD}{data['customField']['name']}{Colors.ENDC}")
        return data['customField']

    def delete_custom_field(self, name):
        if not self._require_auth():
            return None

        field = self._get_field_by_name(name)
        if not field:
            return None

        url = f"{BASE_URL}/custom-fields/{field['id']}"
        response = requests.delete(url, headers=self.auth_header, verify=False)
        data = response.json()

        if data.get('success'):
            self._print_success(f"Custom field '{name}' deleted")
            return True
        self._print_error("Failed to delete")
        return False

    # Command handlers:
    def _handle_user_commands(self, cmd_lower):
        if cmd_lower == "register":
            username = input("  Username: ").strip()
            password = input("  Password: ").strip()
            self.register(username, password)
            self._reset_pagination()
            return True
        elif cmd_lower == "login":
            username = input("  Username: ").strip()
            password = input("  Password: ").strip()
            self.login(username, password)
            self._reset_pagination()
            return True
        elif cmd_lower == "logout":
            self.logout()
            return True
        return False

    def _handle_ticket_commands(self, cmd_lower, cmd_parts):
        if cmd_lower == "list":
            if len(cmd_parts) > 1 and cmd_parts[1].lower() == "more":
                if not self.last_command_was_list:
                    self._print_info("Can't use 'list more' when not in list view")
                elif self.tickets_has_more and self.tickets_cursor:
                    self.list_tickets(use_cursor=True)
                else:
                    self._print_info("No more tickets")
            else:
                self.list_tickets(use_cursor=False)
            self.last_command_was_list = True
            return True
        elif cmd_lower == "create":
            self._reset_pagination()
            print(f"  {Colors.CYAN}(Use 'list' to see tickets, 'fields' to see custom fields){Colors.ENDC}")
            title = input("  Title: ").strip()
            description = input("  Description: ").strip()
            depends_input = input("  Depends on (comma-separated refs, or empty): ").strip()
            depends_on = [d.strip() for d in depends_input.split(",")] if depends_input else None
            custom_fields = {}
            fields = self._fetch_all_fields()
            if fields:
                print(f"  {Colors.CYAN}Custom fields (press Enter to skip):{Colors.ENDC}")
                for field in fields:
                    value = input(f"    {field['label']} ({field['name']}): ").strip()
                    if value:
                        custom_fields[field['name']] = value
            self.create_ticket(title, description, depends_on, custom_fields if custom_fields else None)
            return True
        elif cmd_lower == "view":
            self._reset_pagination()
            print(f"  {Colors.CYAN}(Use 'list' to see tickets){Colors.ENDC}")
            ref = input("  Ticket ref: ").strip().upper()
            self.view_ticket(ref)
            return True
        elif cmd_lower == "update":
            self._reset_pagination()
            print(f"  {Colors.CYAN}(Use 'list' to see tickets){Colors.ENDC}")
            ref = input("  Ticket ref: ").strip().upper()
            print(f"  {Colors.CYAN}Press Enter to keep current value{Colors.ENDC}")
            title = input("  New title: ").strip() or None
            description = input("  New description: ").strip() or None
            self.update_ticket(ref, title=title, description=description)
            return True
        elif cmd_lower == "stage":
            self._reset_pagination()
            print(f"  {Colors.CYAN}(Use 'list' to see tickets){Colors.ENDC}")
            ref = input("  Ticket ref: ").strip().upper()
            print(f"  {Colors.CYAN}Stages: Open, In Progress, Review, Closed{Colors.ENDC}")
            stage = input("  New stage: ").strip()
            self.change_stage(ref, stage)
            return True
        return False

    def _handle_field_commands(self, cmd_lower):
        if cmd_lower == "fields":
            self._reset_pagination()
            self.list_custom_fields()
            return True
        elif cmd_lower == "addfield":
            self._reset_pagination()
            name = input("  Field name: ").strip()
            label = input("  Field label: ").strip()
            self.create_custom_field(name, label)
            return True
        elif cmd_lower == "editfield":
            self._reset_pagination()
            print(f"  {Colors.CYAN}(Use 'fields' to see custom fields){Colors.ENDC}")
            name = input("  Field name: ").strip()
            label = input("  New label: ").strip()
            self.update_custom_field(name, label)
            return True
        elif cmd_lower == "delfield":
            self._reset_pagination()
            print(f"  {Colors.CYAN}(Use 'fields' to see custom fields){Colors.ENDC}")
            name = input("  Field name: ").strip()
            self.delete_custom_field(name)
            return True
        return False

    def run(self):
        print(f"\n{Colors.BOLD}{Colors.HEADER}Welcome to TicketForge CLI{Colors.ENDC}")
        self._print_help()

        while True:
            try:
                user_display = f"[{Colors.GREEN}{self.username}{Colors.ENDC}]" if self.username else ""
                command = input(f"{user_display}> ").strip()
                cmd_parts = command.split()
                cmd_lower = cmd_parts[0].lower() if cmd_parts else ""

                if not command:
                    continue

                if self._handle_user_commands(cmd_lower):
                    continue
                if self._handle_ticket_commands(cmd_lower, cmd_parts):
                    continue
                if self._handle_field_commands(cmd_lower):
                    continue

                if cmd_lower == "help":
                    self._reset_pagination()
                    self._print_help()
                elif cmd_lower == "exit":
                    print(f"{Colors.CYAN}Goodbye!{Colors.ENDC}")
                    break
                else:
                    print(f"{Colors.YELLOW}Unknown command. Type 'help' for commands.{Colors.ENDC}")

            except KeyboardInterrupt:
                print(f"\n{Colors.CYAN}Goodbye!{Colors.ENDC}")
                break
            except Exception as e:
                print(f"{Colors.RED}Error: {str(e)}{Colors.ENDC}")


if __name__ == "__main__":
    cli = TicketForgeCLI()
    cli.run()
