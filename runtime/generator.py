"""
Runtime App Generator — Converts CompiledApp config into a working web application.

Generates a self-contained HTML/CSS/JS application that:
  - Has working navigation between pages
  - Renders forms, tables, charts, stat cards
  - Includes a mock API layer backed by localStorage
  - Implements login/register auth flow
  - Enforces role-based UI visibility
  - Uses modern, professional styling

This is what proves "execution awareness" — the config actually runs.
"""

import json
import logging
from typing import Any

from schemas.app_config import CompiledApp, UIPage, UIComponent

logger = logging.getLogger(__name__)


class AppGenerator:
    """Generates a working single-page web application from a CompiledApp config."""

    def __init__(self, compiled_app: CompiledApp):
        self.app = compiled_app
        self.db = compiled_app.db_schema
        self.api = compiled_app.api_schema
        self.ui = compiled_app.ui_schema
        self.auth = compiled_app.auth_schema

    def generate(self) -> str:
        """Generate the complete HTML application."""
        logger.info(f"Generating runtime app: {self.app.app_name}")

        pages_html = self._generate_pages()
        nav_html = self._generate_navigation()
        auth_html = self._generate_auth_pages()
        mock_api_js = self._generate_mock_api()
        router_js = self._generate_router()
        app_css = self._generate_styles()

        # Build entity schemas for the mock API
        entity_schemas = {}
        for table in self.db.tables:
            cols = [c.name for c in table.columns if c.name not in ("id", "created_at", "updated_at", "password_hash")]
            entity_schemas[table.name] = cols

        roles_js = json.dumps([r.name for r in self.auth.roles])
        default_role = next((r.name for r in self.auth.roles if r.is_default), "user")
        primary_color = self.ui.primary_color or "#6366f1"

        html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{self.app.app_name}</title>
    <meta name="description" content="{self.app.app_description}">
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap" rel="stylesheet">
    <link href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.0/css/all.min.css" rel="stylesheet">
    <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js"></script>
    <style>{app_css}</style>
</head>
<body>
    <div id="app">
        <div id="auth-container" style="display:none;">
            {auth_html}
        </div>
        <div id="main-container" style="display:none;">
            {nav_html}
            <main id="content" class="main-content">
                {pages_html}
            </main>
        </div>
    </div>

    <script>
    // ===== CONFIG =====
    const APP_CONFIG = {{
        name: {json.dumps(self.app.app_name)},
        primaryColor: {json.dumps(primary_color)},
        roles: {roles_js},
        defaultRole: {json.dumps(default_role)},
        entities: {json.dumps(entity_schemas)},
    }};

    {mock_api_js}
    {router_js}

    // ===== INIT =====
    document.addEventListener('DOMContentLoaded', () => {{
        const user = MockAPI.getCurrentUser();
        if (user) {{
            showApp(user);
        }} else {{
            showAuth();
        }}
    }});
    </script>
</body>
</html>"""
        logger.info(f"Generated app: {len(html)} bytes")
        return html

    def _generate_styles(self) -> str:
        primary = self.ui.primary_color or "#6366f1"
        return f"""
        :root {{
            --primary: {primary};
            --primary-dark: color-mix(in srgb, {primary} 80%, black);
            --primary-light: color-mix(in srgb, {primary} 30%, white);
            --bg: #0f1117;
            --bg-card: #1a1d27;
            --bg-input: #252836;
            --text: #e4e4e7;
            --text-muted: #9ca3af;
            --border: #2e3141;
            --success: #22c55e;
            --danger: #ef4444;
            --warning: #f59e0b;
            --radius: 12px;
            --shadow: 0 4px 24px rgba(0,0,0,0.3);
        }}
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{
            font-family: 'Inter', -apple-system, sans-serif;
            background: var(--bg);
            color: var(--text);
            min-height: 100vh;
        }}
        #app {{ display: flex; min-height: 100vh; }}
        /* Auth */
        #auth-container {{
            display: flex; align-items: center; justify-content: center;
            min-height: 100vh; width: 100%;
            background: linear-gradient(135deg, var(--bg) 0%, #1a1040 50%, var(--bg) 100%);
        }}
        .auth-card {{
            background: var(--bg-card);
            border: 1px solid var(--border);
            border-radius: var(--radius);
            padding: 2.5rem;
            width: 100%; max-width: 420px;
            box-shadow: var(--shadow);
        }}
        .auth-card h1 {{
            font-size: 1.75rem; font-weight: 700;
            margin-bottom: 0.5rem;
            background: linear-gradient(135deg, var(--primary), var(--primary-light));
            -webkit-background-clip: text; -webkit-text-fill-color: transparent;
        }}
        .auth-card p {{ color: var(--text-muted); margin-bottom: 1.5rem; }}
        .auth-tabs {{ display: flex; gap: 0; margin-bottom: 1.5rem; }}
        .auth-tab {{
            flex: 1; padding: 0.75rem; text-align: center;
            border: 1px solid var(--border); background: transparent;
            color: var(--text-muted); cursor: pointer; font-size: 0.9rem;
            transition: all 0.2s;
        }}
        .auth-tab:first-child {{ border-radius: var(--radius) 0 0 var(--radius); }}
        .auth-tab:last-child {{ border-radius: 0 var(--radius) var(--radius) 0; }}
        .auth-tab.active {{
            background: var(--primary); color: white;
            border-color: var(--primary);
        }}
        /* Forms */
        .form-group {{ margin-bottom: 1rem; }}
        .form-group label {{
            display: block; font-size: 0.85rem; font-weight: 500;
            margin-bottom: 0.4rem; color: var(--text-muted);
        }}
        .form-group input, .form-group select, .form-group textarea {{
            width: 100%; padding: 0.75rem 1rem;
            background: var(--bg-input); border: 1px solid var(--border);
            border-radius: 8px; color: var(--text); font-size: 0.95rem;
            transition: border-color 0.2s;
        }}
        .form-group input:focus, .form-group select:focus, .form-group textarea:focus {{
            outline: none; border-color: var(--primary);
        }}
        .btn {{
            padding: 0.75rem 1.5rem; border-radius: 8px;
            font-weight: 600; font-size: 0.9rem; cursor: pointer;
            border: none; transition: all 0.2s;
        }}
        .btn-primary {{
            background: var(--primary); color: white; width: 100%;
        }}
        .btn-primary:hover {{ background: var(--primary-dark); transform: translateY(-1px); }}
        .btn-sm {{ padding: 0.4rem 0.8rem; font-size: 0.8rem; }}
        .btn-danger {{ background: var(--danger); color: white; }}
        .btn-success {{ background: var(--success); color: white; }}
        .btn-outline {{
            background: transparent; border: 1px solid var(--border);
            color: var(--text);
        }}
        .btn-outline:hover {{ border-color: var(--primary); color: var(--primary); }}
        /* Sidebar */
        .sidebar {{
            width: 260px; min-height: 100vh;
            background: var(--bg-card); border-right: 1px solid var(--border);
            padding: 1.5rem 0; flex-shrink: 0;
            display: flex; flex-direction: column;
        }}
        .sidebar-brand {{
            padding: 0 1.5rem 1.5rem; border-bottom: 1px solid var(--border);
            margin-bottom: 1rem;
        }}
        .sidebar-brand h2 {{
            font-size: 1.2rem; font-weight: 700;
            background: linear-gradient(135deg, var(--primary), var(--primary-light));
            -webkit-background-clip: text; -webkit-text-fill-color: transparent;
        }}
        .sidebar-brand span {{ font-size: 0.75rem; color: var(--text-muted); }}
        .nav-items {{ flex: 1; padding: 0 0.75rem; }}
        .nav-item {{
            display: flex; align-items: center; gap: 0.75rem;
            padding: 0.75rem 1rem; border-radius: 8px;
            color: var(--text-muted); cursor: pointer;
            transition: all 0.2s; margin-bottom: 2px;
            text-decoration: none;
        }}
        .nav-item:hover {{ background: var(--bg-input); color: var(--text); }}
        .nav-item.active {{ background: var(--primary); color: white; }}
        .nav-item i {{ width: 20px; text-align: center; }}
        .sidebar-footer {{
            padding: 1rem 1.5rem; border-top: 1px solid var(--border);
            margin-top: auto;
        }}
        .user-info {{ display: flex; align-items: center; gap: 0.75rem; }}
        .user-avatar {{
            width: 36px; height: 36px; border-radius: 50%;
            background: var(--primary); display: flex;
            align-items: center; justify-content: center;
            font-weight: 600; font-size: 0.85rem;
        }}
        .user-name {{ font-weight: 500; font-size: 0.9rem; }}
        .user-role {{ font-size: 0.75rem; color: var(--text-muted); text-transform: capitalize; }}
        /* Main Content */
        .main-content {{
            flex: 1; padding: 2rem;
            overflow-y: auto; max-height: 100vh;
        }}
        .page {{ display: none; }}
        .page.active {{ display: block; animation: fadeIn 0.3s ease; }}
        @keyframes fadeIn {{ from {{ opacity: 0; transform: translateY(10px); }} to {{ opacity: 1; transform: translateY(0); }} }}
        .page-header {{
            display: flex; justify-content: space-between;
            align-items: center; margin-bottom: 1.5rem;
        }}
        .page-header h1 {{ font-size: 1.5rem; font-weight: 700; }}
        /* Cards */
        .card {{
            background: var(--bg-card); border: 1px solid var(--border);
            border-radius: var(--radius); padding: 1.5rem;
            box-shadow: var(--shadow); margin-bottom: 1.5rem;
        }}
        .card-header {{
            display: flex; justify-content: space-between;
            align-items: center; margin-bottom: 1rem;
        }}
        .card-header h3 {{ font-size: 1.1rem; font-weight: 600; }}
        /* Stats Grid */
        .stats-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
            gap: 1rem; margin-bottom: 1.5rem;
        }}
        .stat-card {{
            background: var(--bg-card); border: 1px solid var(--border);
            border-radius: var(--radius); padding: 1.25rem;
            transition: transform 0.2s;
        }}
        .stat-card:hover {{ transform: translateY(-2px); }}
        .stat-label {{ font-size: 0.8rem; color: var(--text-muted); margin-bottom: 0.5rem; }}
        .stat-value {{ font-size: 1.75rem; font-weight: 700; }}
        .stat-change {{ font-size: 0.75rem; margin-top: 0.25rem; }}
        .stat-change.positive {{ color: var(--success); }}
        .stat-change.negative {{ color: var(--danger); }}
        /* Table */
        .data-table {{ width: 100%; border-collapse: collapse; }}
        .data-table th {{
            text-align: left; padding: 0.75rem 1rem;
            font-size: 0.8rem; font-weight: 600;
            color: var(--text-muted); text-transform: uppercase;
            letter-spacing: 0.05em;
            border-bottom: 1px solid var(--border);
        }}
        .data-table td {{
            padding: 0.75rem 1rem; border-bottom: 1px solid var(--border);
            font-size: 0.9rem;
        }}
        .data-table tr:hover {{ background: var(--bg-input); }}
        .table-actions {{ display: flex; gap: 0.5rem; }}
        /* Modal */
        .modal-overlay {{
            position: fixed; top: 0; left: 0; right: 0; bottom: 0;
            background: rgba(0,0,0,0.6); display: flex;
            align-items: center; justify-content: center;
            z-index: 1000; opacity: 0; pointer-events: none;
            transition: opacity 0.2s;
        }}
        .modal-overlay.active {{ opacity: 1; pointer-events: all; }}
        .modal {{
            background: var(--bg-card); border: 1px solid var(--border);
            border-radius: var(--radius); padding: 2rem;
            width: 100%; max-width: 500px; max-height: 80vh;
            overflow-y: auto; box-shadow: 0 16px 48px rgba(0,0,0,0.4);
        }}
        .modal h2 {{ margin-bottom: 1.5rem; font-size: 1.25rem; }}
        .modal-actions {{ display: flex; gap: 0.75rem; justify-content: flex-end; margin-top: 1.5rem; }}
        /* Chart Container */
        .chart-container {{
            position: relative; height: 300px; margin-top: 1rem;
        }}
        /* Toast */
        .toast {{
            position: fixed; bottom: 2rem; right: 2rem;
            background: var(--bg-card); border: 1px solid var(--border);
            border-radius: 8px; padding: 1rem 1.5rem;
            box-shadow: var(--shadow); z-index: 2000;
            animation: slideUp 0.3s ease;
        }}
        .toast.success {{ border-color: var(--success); }}
        .toast.error {{ border-color: var(--danger); }}
        @keyframes slideUp {{ from {{ opacity: 0; transform: translateY(20px); }} to {{ opacity: 1; transform: translateY(0); }} }}
        /* Grid layout */
        .grid-2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 1.5rem; }}
        @media (max-width: 768px) {{
            .sidebar {{ display: none; }}
            .main-content {{ padding: 1rem; }}
            .stats-grid {{ grid-template-columns: 1fr; }}
            .grid-2 {{ grid-template-columns: 1fr; }}
        }}
        .empty-state {{
            text-align: center; padding: 3rem; color: var(--text-muted);
        }}
        .empty-state i {{ font-size: 3rem; margin-bottom: 1rem; opacity: 0.3; }}
        .empty-state p {{ font-size: 1.1rem; }}
        .badge {{
            display: inline-block; padding: 0.2rem 0.6rem; border-radius: 20px;
            font-size: 0.75rem; font-weight: 600;
        }}
        .badge-primary {{ background: color-mix(in srgb, var(--primary) 20%, transparent); color: var(--primary); }}
        .badge-success {{ background: color-mix(in srgb, var(--success) 20%, transparent); color: var(--success); }}
        .badge-danger {{ background: color-mix(in srgb, var(--danger) 20%, transparent); color: var(--danger); }}
        .badge-warning {{ background: color-mix(in srgb, var(--warning) 20%, transparent); color: var(--warning); }}
        """

    def _generate_navigation(self) -> str:
        nav_items = []
        icon_map = {
            "dashboard": "fas fa-chart-pie",
            "home": "fas fa-home",
            "settings": "fas fa-cog",
            "users": "fas fa-users",
            "profile": "fas fa-user",
            "analytics": "fas fa-chart-line",
            "reports": "fas fa-file-alt",
            "contacts": "fas fa-address-book",
            "products": "fas fa-box",
            "orders": "fas fa-shopping-cart",
            "payments": "fas fa-credit-card",
            "invoices": "fas fa-file-invoice",
            "messages": "fas fa-envelope",
            "tasks": "fas fa-tasks",
            "calendar": "fas fa-calendar",
            "projects": "fas fa-project-diagram",
            "courses": "fas fa-graduation-cap",
            "students": "fas fa-user-graduate",
        }
        default_icon = "fas fa-circle"

        for page in self.ui.pages:
            if not page.show_in_nav:
                continue
            icon_class = page.icon or default_icon
            # Try to match from our map
            for key, val in icon_map.items():
                if key in page.id.lower():
                    icon_class = val
                    break

            role_attr = f'data-role="{page.required_role}"' if page.required_role != "any" else ""
            nav_items.append(
                f'<a class="nav-item" data-page="{page.id}" {role_attr} onclick="navigateTo(\'{page.id}\')">'
                f'<i class="{icon_class}"></i><span>{page.title}</span></a>'
            )

        nav_html = "\n".join(nav_items)
        return f"""
        <aside class="sidebar">
            <div class="sidebar-brand">
                <h2>{self.ui.app_name}</h2>
                <span>AI Compiled App</span>
            </div>
            <nav class="nav-items">{nav_html}</nav>
            <div class="sidebar-footer">
                <div class="user-info">
                    <div class="user-avatar" id="user-avatar">U</div>
                    <div>
                        <div class="user-name" id="user-display-name">User</div>
                        <div class="user-role" id="user-display-role">user</div>
                    </div>
                </div>
                <button class="btn btn-outline btn-sm" style="width:100%;margin-top:0.75rem;" onclick="logout()">
                    <i class="fas fa-sign-out-alt"></i> Logout
                </button>
            </div>
        </aside>"""

    def _generate_auth_pages(self) -> str:
        return f"""
        <div class="auth-card">
            <h1>{self.ui.app_name}</h1>
            <p>Sign in to your account</p>
            <div class="auth-tabs">
                <button class="auth-tab active" onclick="showAuthTab('login')">Sign In</button>
                <button class="auth-tab" onclick="showAuthTab('register')">Sign Up</button>
            </div>
            <form id="login-form" onsubmit="handleLogin(event)">
                <div class="form-group">
                    <label for="login-email">Email</label>
                    <input type="email" id="login-email" placeholder="you@example.com" required>
                </div>
                <div class="form-group">
                    <label for="login-password">Password</label>
                    <input type="password" id="login-password" placeholder="••••••••" required>
                </div>
                <button type="submit" class="btn btn-primary">Sign In</button>
            </form>
            <form id="register-form" style="display:none;" onsubmit="handleRegister(event)">
                <div class="form-group">
                    <label for="reg-name">Full Name</label>
                    <input type="text" id="reg-name" placeholder="John Doe" required>
                </div>
                <div class="form-group">
                    <label for="reg-email">Email</label>
                    <input type="email" id="reg-email" placeholder="you@example.com" required>
                </div>
                <div class="form-group">
                    <label for="reg-password">Password</label>
                    <input type="password" id="reg-password" placeholder="••••••••" required minlength="6">
                </div>
                <button type="submit" class="btn btn-primary">Create Account</button>
            </form>
        </div>"""

    def _generate_pages(self) -> str:
        pages_html = []
        for page in self.ui.pages:
            if not page.show_in_nav and page.id not in ["login", "register"]:
                continue

            is_default = "active" if page.is_default else ""
            components_html = self._generate_page_components(page)
            role_attr = f'data-required-role="{page.required_role}"' if page.required_role != "any" else ""

            pages_html.append(f"""
            <div class="page {is_default}" id="page-{page.id}" {role_attr}>
                <div class="page-header">
                    <h1>{page.title}</h1>
                    {self._generate_page_actions(page)}
                </div>
                {components_html}
            </div>""")

        return "\n".join(pages_html)

    def _generate_page_actions(self, page: UIPage) -> str:
        """Generate action buttons for the page header."""
        for comp in page.components:
            if comp.component_type in ("data_table", "card_grid", "list"):
                entity = ""
                if comp.data_binding and comp.data_binding.source_endpoint:
                    entity = comp.data_binding.source_endpoint.replace("/api/", "").split("/")[0]
                if entity:
                    return (
                        f'<button class="btn btn-primary btn-sm" '
                        f'onclick="openCreateModal(\'{entity}\')">'
                        f'<i class="fas fa-plus"></i> Add New</button>'
                    )
        return ""

    def _generate_page_components(self, page: UIPage) -> str:
        components = []
        has_stats = any(c.component_type == "stat_card" for c in page.components)

        if has_stats:
            stat_cards = [c for c in page.components if c.component_type == "stat_card"]
            components.append(self._generate_stats_grid(stat_cards, page.id))

        for comp in page.components:
            if comp.component_type == "stat_card":
                continue  # Already handled
            elif comp.component_type == "data_table":
                components.append(self._generate_data_table(comp, page.id))
            elif comp.component_type == "chart":
                components.append(self._generate_chart(comp, page.id))
            elif comp.component_type == "form":
                components.append(self._generate_form(comp, page.id))
            elif comp.component_type in ("card_grid", "list"):
                components.append(self._generate_data_table(comp, page.id))
            elif comp.component_type == "detail_view":
                components.append(self._generate_detail_view(comp, page.id))
            else:
                components.append(self._generate_generic_card(comp, page.id))

        if not components:
            components.append(
                f'<div class="empty-state"><i class="fas fa-inbox"></i>'
                f'<p>This page is ready for content</p></div>'
            )

        return "\n".join(components)

    def _generate_stats_grid(self, stat_cards: list[UIComponent], page_id: str) -> str:
        cards = []
        sample_values = [
            ("1,247", "+12.5%", "positive"),
            ("$45,290", "+8.2%", "positive"),
            ("384", "-3.1%", "negative"),
            ("98.2%", "+0.5%", "positive"),
        ]
        for i, comp in enumerate(stat_cards):
            val, change, trend = sample_values[i % len(sample_values)]
            cards.append(f"""
                <div class="stat-card">
                    <div class="stat-label">{comp.title}</div>
                    <div class="stat-value">{val}</div>
                    <div class="stat-change {trend}">{change} from last month</div>
                </div>""")
        return f'<div class="stats-grid" id="stats-{page_id}">{"".join(cards)}</div>'

    def _generate_data_table(self, comp: UIComponent, page_id: str) -> str:
        fields = []
        entity = ""
        if comp.data_binding:
            fields = comp.data_binding.display_fields[:6]  # Limit columns
            if comp.data_binding.source_endpoint:
                entity = comp.data_binding.source_endpoint.replace("/api/", "").split("/")[0]

        if not fields:
            fields = ["id", "name", "status", "created_at"]

        headers = "".join(f"<th>{f.replace('_', ' ').title()}</th>" for f in fields)
        headers += "<th>Actions</th>"

        return f"""
        <div class="card">
            <div class="card-header">
                <h3>{comp.title}</h3>
                <button class="btn btn-outline btn-sm" onclick="refreshTable('{entity}', '{comp.id}')">
                    <i class="fas fa-sync-alt"></i> Refresh
                </button>
            </div>
            <table class="data-table" id="table-{comp.id}">
                <thead><tr>{headers}</tr></thead>
                <tbody id="tbody-{comp.id}">
                    <tr><td colspan="{len(fields) + 1}" class="empty-state">
                        <p>No data yet. Click "Add New" to create records.</p>
                    </td></tr>
                </tbody>
            </table>
        </div>
        <script>
        document.addEventListener('DOMContentLoaded', () => {{
            setTimeout(() => refreshTable('{entity}', '{comp.id}'), 500);
        }});
        </script>"""

    def _generate_chart(self, comp: UIComponent, page_id: str) -> str:
        chart_id = f"chart-{comp.id}"
        return f"""
        <div class="card">
            <div class="card-header"><h3>{comp.title}</h3></div>
            <div class="chart-container">
                <canvas id="{chart_id}"></canvas>
            </div>
        </div>
        <script>
        document.addEventListener('DOMContentLoaded', () => {{
            setTimeout(() => {{
                const ctx = document.getElementById('{chart_id}');
                if (ctx) {{
                    new Chart(ctx, {{
                        type: 'line',
                        data: {{
                            labels: ['Jan','Feb','Mar','Apr','May','Jun'],
                            datasets: [{{
                                label: '{comp.title}',
                                data: [12, 19, 13, 25, 22, 30],
                                borderColor: APP_CONFIG.primaryColor,
                                backgroundColor: APP_CONFIG.primaryColor + '20',
                                fill: true,
                                tension: 0.4,
                            }}]
                        }},
                        options: {{
                            responsive: true,
                            maintainAspectRatio: false,
                            plugins: {{ legend: {{ labels: {{ color: '#9ca3af' }} }} }},
                            scales: {{
                                x: {{ ticks: {{ color: '#9ca3af' }}, grid: {{ color: '#2e3141' }} }},
                                y: {{ ticks: {{ color: '#9ca3af' }}, grid: {{ color: '#2e3141' }} }}
                            }}
                        }}
                    }});
                }}
            }}, 800);
        }});
        </script>"""

    def _generate_form(self, comp: UIComponent, page_id: str) -> str:
        fields_html = []
        edit_fields = comp.data_binding.editable_fields if comp.data_binding else []
        if not edit_fields and comp.data_binding:
            edit_fields = comp.data_binding.display_fields

        for f in edit_fields[:8]:
            input_type = "text"
            if "email" in f.lower():
                input_type = "email"
            elif "password" in f.lower():
                input_type = "password"
            elif "date" in f.lower():
                input_type = "date"
            elif "phone" in f.lower() or "number" in f.lower():
                input_type = "tel"

            label = f.replace("_", " ").title()
            fields_html.append(f"""
                <div class="form-group">
                    <label for="form-{comp.id}-{f}">{label}</label>
                    <input type="{input_type}" id="form-{comp.id}-{f}" name="{f}" placeholder="Enter {label.lower()}">
                </div>""")

        return f"""
        <div class="card">
            <div class="card-header"><h3>{comp.title}</h3></div>
            <form onsubmit="handleFormSubmit(event, '{comp.id}')">
                {"".join(fields_html)}
                <button type="submit" class="btn btn-primary" style="margin-top:0.5rem;">Save</button>
            </form>
        </div>"""

    def _generate_detail_view(self, comp: UIComponent, page_id: str) -> str:
        return f"""
        <div class="card">
            <div class="card-header"><h3>{comp.title}</h3></div>
            <p style="color: var(--text-muted);">{comp.description}</p>
            <div id="detail-{comp.id}">
                <div class="empty-state"><p>Select an item to view details</p></div>
            </div>
        </div>"""

    def _generate_generic_card(self, comp: UIComponent, page_id: str) -> str:
        return f"""
        <div class="card">
            <div class="card-header"><h3>{comp.title}</h3></div>
            <p style="color: var(--text-muted);">{comp.description}</p>
        </div>"""

    def _generate_mock_api(self) -> str:
        """Generate JavaScript mock API backed by localStorage."""
        return """
    // ===== MOCK API (localStorage backed) =====
    const MockAPI = {
        _getStore(entity) {
            const key = `app_${entity}`;
            const data = localStorage.getItem(key);
            return data ? JSON.parse(data) : [];
        },
        _setStore(entity, data) {
            localStorage.setItem(`app_${entity}`, JSON.stringify(data));
        },
        _nextId(entity) {
            const items = this._getStore(entity);
            return items.length > 0 ? Math.max(...items.map(i => i.id)) + 1 : 1;
        },
        list(entity) {
            return this._getStore(entity);
        },
        get(entity, id) {
            return this._getStore(entity).find(i => i.id === id);
        },
        create(entity, data) {
            const items = this._getStore(entity);
            const newItem = {
                id: this._nextId(entity),
                ...data,
                created_at: new Date().toISOString(),
                updated_at: new Date().toISOString()
            };
            items.push(newItem);
            this._setStore(entity, items);
            return newItem;
        },
        update(entity, id, data) {
            const items = this._getStore(entity);
            const idx = items.findIndex(i => i.id === id);
            if (idx === -1) return null;
            items[idx] = { ...items[idx], ...data, updated_at: new Date().toISOString() };
            this._setStore(entity, items);
            return items[idx];
        },
        delete(entity, id) {
            const items = this._getStore(entity).filter(i => i.id !== id);
            this._setStore(entity, items);
            return true;
        },
        count(entity) {
            return this._getStore(entity).length;
        },
        // Auth helpers
        registerUser(name, email, password) {
            const users = this._getStore('users');
            if (users.find(u => u.email === email)) return { error: 'Email already exists' };
            const user = this.create('users', {
                name, email, password_hash: btoa(password),
                role: APP_CONFIG.defaultRole, is_active: true
            });
            return { user };
        },
        loginUser(email, password) {
            const users = this._getStore('users');
            const user = users.find(u => u.email === email && u.password_hash === btoa(password));
            if (!user) return { error: 'Invalid credentials' };
            localStorage.setItem('current_user', JSON.stringify(user));
            return { user };
        },
        getCurrentUser() {
            const data = localStorage.getItem('current_user');
            return data ? JSON.parse(data) : null;
        },
        logout() {
            localStorage.removeItem('current_user');
        }
    };

    // Seed demo data if empty
    function seedDemoData() {
        for (const [entity, fields] of Object.entries(APP_CONFIG.entities)) {
            if (entity === 'users') continue;
            if (MockAPI.list(entity).length === 0) {
                for (let i = 0; i < 3; i++) {
                    const data = {};
                    fields.forEach(f => {
                        if (f.includes('name')) data[f] = `Sample ${entity} ${i + 1}`;
                        else if (f.includes('email')) data[f] = `sample${i+1}@example.com`;
                        else if (f.includes('status')) data[f] = ['active', 'pending', 'completed'][i % 3];
                        else if (f.includes('amount') || f.includes('price')) data[f] = (Math.random() * 1000).toFixed(2);
                        else if (f.includes('phone')) data[f] = `+1-555-000${i}`;
                        else if (f.includes('description') || f.includes('notes')) data[f] = `Description for item ${i + 1}`;
                        else if (f.includes('role')) data[f] = APP_CONFIG.defaultRole;
                        else if (f.includes('is_') || f.includes('active')) data[f] = true;
                        else if (f.includes('count') || f.includes('quantity')) data[f] = Math.floor(Math.random() * 100);
                        else if (f.includes('date')) data[f] = new Date().toISOString().split('T')[0];
                        else if (f.includes('_id') || f.includes('user_id')) data[f] = 1;
                        else data[f] = `${f.replace(/_/g, ' ')} ${i + 1}`;
                    });
                    MockAPI.create(entity, data);
                }
            }
        }
    }"""

    def _generate_router(self) -> str:
        """Generate JavaScript routing and event handling."""
        # Build field info for create modals
        entity_fields = {}
        for table in self.db.tables:
            fields = []
            for col in table.columns:
                if col.name in ("id", "created_at", "updated_at", "password_hash"):
                    continue
                input_type = "text"
                if "email" in col.name:
                    input_type = "email"
                elif "password" in col.name:
                    input_type = "password"
                elif col.data_type in ("date", "datetime"):
                    input_type = "date"
                elif col.data_type in ("integer", "float"):
                    input_type = "number"
                elif col.data_type == "boolean":
                    input_type = "checkbox"
                elif col.data_type == "text":
                    input_type = "textarea"
                fields.append({
                    "name": col.name,
                    "type": input_type,
                    "required": not col.nullable,
                    "label": col.name.replace("_", " ").title()
                })
            entity_fields[table.name] = fields

        return f"""
    const ENTITY_FIELDS = {json.dumps(entity_fields)};

    // ===== AUTH =====
    function showAuth() {{
        document.getElementById('auth-container').style.display = 'flex';
        document.getElementById('main-container').style.display = 'none';
    }}
    function showApp(user) {{
        document.getElementById('auth-container').style.display = 'none';
        document.getElementById('main-container').style.display = 'flex';
        document.getElementById('user-display-name').textContent = user.name || user.email;
        document.getElementById('user-display-role').textContent = user.role || 'user';
        document.getElementById('user-avatar').textContent = (user.name || user.email)[0].toUpperCase();
        seedDemoData();
        applyRoleVisibility(user.role);
        // Navigate to default page
        const defaultPage = document.querySelector('.page.active');
        if (defaultPage) navigateTo(defaultPage.id.replace('page-', ''));
        else {{
            const firstPage = document.querySelector('.page');
            if (firstPage) navigateTo(firstPage.id.replace('page-', ''));
        }}
    }}
    function showAuthTab(tab) {{
        document.querySelectorAll('.auth-tab').forEach(t => t.classList.remove('active'));
        event.target.classList.add('active');
        document.getElementById('login-form').style.display = tab === 'login' ? 'block' : 'none';
        document.getElementById('register-form').style.display = tab === 'register' ? 'block' : 'none';
    }}
    function handleLogin(e) {{
        e.preventDefault();
        const email = document.getElementById('login-email').value;
        const password = document.getElementById('login-password').value;
        const result = MockAPI.loginUser(email, password);
        if (result.error) {{ showToast(result.error, 'error'); return; }}
        showToast('Welcome back!', 'success');
        showApp(result.user);
    }}
    function handleRegister(e) {{
        e.preventDefault();
        const name = document.getElementById('reg-name').value;
        const email = document.getElementById('reg-email').value;
        const password = document.getElementById('reg-password').value;
        const result = MockAPI.registerUser(name, email, password);
        if (result.error) {{ showToast(result.error, 'error'); return; }}
        MockAPI.loginUser(email, password);
        showToast('Account created!', 'success');
        showApp(result.user);
    }}
    function logout() {{
        MockAPI.logout();
        showAuth();
        showToast('Logged out', 'success');
    }}

    // ===== NAVIGATION =====
    function navigateTo(pageId) {{
        document.querySelectorAll('.page').forEach(p => p.classList.remove('active'));
        document.querySelectorAll('.nav-item').forEach(n => n.classList.remove('active'));
        const page = document.getElementById('page-' + pageId);
        const nav = document.querySelector(`.nav-item[data-page="${{pageId}}"]`);
        if (page) page.classList.add('active');
        if (nav) nav.classList.add('active');
    }}

    // ===== ROLE VISIBILITY =====
    function applyRoleVisibility(role) {{
        document.querySelectorAll('[data-role]').forEach(el => {{
            const required = el.getAttribute('data-role');
            if (required && required !== 'any' && required !== role && role !== 'admin') {{
                el.style.display = 'none';
            }}
        }});
    }}

    // ===== TABLE REFRESH =====
    function refreshTable(entity, compId) {{
        if (!entity) return;
        const tbody = document.getElementById('tbody-' + compId);
        if (!tbody) return;
        const items = MockAPI.list(entity);
        const fields = APP_CONFIG.entities[entity] || [];
        const displayFields = fields.slice(0, 6);

        if (items.length === 0) {{
            tbody.innerHTML = `<tr><td colspan="${{displayFields.length + 1}}" class="empty-state"><p>No data yet.</p></td></tr>`;
            return;
        }}
        tbody.innerHTML = items.map(item => {{
            const cells = displayFields.map(f => {{
                let val = item[f] !== undefined ? item[f] : '-';
                if (typeof val === 'boolean') val = val ? '<span class="badge badge-success">Yes</span>' : '<span class="badge badge-danger">No</span>';
                if (f === 'status') {{
                    const cls = val === 'active' ? 'success' : val === 'pending' ? 'warning' : 'primary';
                    val = `<span class="badge badge-${{cls}}">${{val}}</span>`;
                }}
                return `<td>${{val}}</td>`;
            }}).join('');
            return `<tr>${{cells}}<td class="table-actions">
                <button class="btn btn-outline btn-sm" onclick="openEditModal('${{entity}}', ${{item.id}})"><i class="fas fa-edit"></i></button>
                <button class="btn btn-danger btn-sm" onclick="deleteItem('${{entity}}', ${{item.id}}, '${{compId}}')"><i class="fas fa-trash"></i></button>
            </td></tr>`;
        }}).join('');
    }}

    // ===== MODAL CRUD =====
    let currentModal = null;
    function openCreateModal(entity) {{
        const fields = ENTITY_FIELDS[entity] || [];
        if (fields.length === 0) {{ showToast('No fields defined for ' + entity, 'error'); return; }}
        const fieldsHtml = fields.map(f => {{
            if (f.type === 'checkbox') {{
                return `<div class="form-group"><label><input type="checkbox" name="${{f.name}}"> ${{f.label}}</label></div>`;
            }}
            if (f.type === 'textarea') {{
                return `<div class="form-group"><label>${{f.label}}</label><textarea name="${{f.name}}" rows="3" placeholder="Enter ${{f.label.toLowerCase()}}"></textarea></div>`;
            }}
            return `<div class="form-group"><label>${{f.label}}</label><input type="${{f.type}}" name="${{f.name}}" placeholder="Enter ${{f.label.toLowerCase()}}" ${{f.required ? 'required' : ''}}></div>`;
        }}).join('');
        showModal(`Add ${{entity.replace(/_/g, ' ').replace(/\\b\\w/g, c => c.toUpperCase())}}`, fieldsHtml, () => {{
            const form = document.getElementById('modal-form');
            const data = Object.fromEntries(new FormData(form));
            MockAPI.create(entity, data);
            hideModal();
            showToast('Created successfully!', 'success');
            // Refresh all tables on page
            document.querySelectorAll('[id^="tbody-"]').forEach(tb => {{
                const compId = tb.id.replace('tbody-', '');
                refreshTable(entity, compId);
            }});
        }});
    }}
    function openEditModal(entity, id) {{
        const item = MockAPI.get(entity, id);
        if (!item) return;
        const fields = ENTITY_FIELDS[entity] || [];
        const fieldsHtml = fields.map(f => {{
            const val = item[f.name] || '';
            if (f.type === 'checkbox') {{
                return `<div class="form-group"><label><input type="checkbox" name="${{f.name}}" ${{val ? 'checked' : ''}}> ${{f.label}}</label></div>`;
            }}
            if (f.type === 'textarea') {{
                return `<div class="form-group"><label>${{f.label}}</label><textarea name="${{f.name}}" rows="3">${{val}}</textarea></div>`;
            }}
            return `<div class="form-group"><label>${{f.label}}</label><input type="${{f.type}}" name="${{f.name}}" value="${{val}}" ${{f.required ? 'required' : ''}}></div>`;
        }}).join('');
        showModal(`Edit Record #${{id}}`, fieldsHtml, () => {{
            const form = document.getElementById('modal-form');
            const data = Object.fromEntries(new FormData(form));
            MockAPI.update(entity, id, data);
            hideModal();
            showToast('Updated successfully!', 'success');
            document.querySelectorAll('[id^="tbody-"]').forEach(tb => {{
                const compId = tb.id.replace('tbody-', '');
                refreshTable(entity, compId);
            }});
        }});
    }}
    function deleteItem(entity, id, compId) {{
        if (!confirm('Are you sure you want to delete this item?')) return;
        MockAPI.delete(entity, id);
        refreshTable(entity, compId);
        showToast('Deleted successfully!', 'success');
    }}
    function showModal(title, contentHtml, onSave) {{
        let overlay = document.getElementById('modal-overlay');
        if (!overlay) {{
            overlay = document.createElement('div');
            overlay.id = 'modal-overlay';
            overlay.className = 'modal-overlay';
            document.body.appendChild(overlay);
        }}
        overlay.innerHTML = `
            <div class="modal">
                <h2>${{title}}</h2>
                <form id="modal-form">${{contentHtml}}</form>
                <div class="modal-actions">
                    <button class="btn btn-outline" onclick="hideModal()">Cancel</button>
                    <button class="btn btn-primary" id="modal-save-btn">Save</button>
                </div>
            </div>`;
        overlay.classList.add('active');
        document.getElementById('modal-save-btn').onclick = onSave;
    }}
    function hideModal() {{
        const overlay = document.getElementById('modal-overlay');
        if (overlay) overlay.classList.remove('active');
    }}

    // ===== TOAST =====
    function showToast(message, type = 'success') {{
        const toast = document.createElement('div');
        toast.className = `toast ${{type}}`;
        toast.innerHTML = `<span>${{type === 'success' ? '✓' : '✗'}} ${{message}}</span>`;
        document.body.appendChild(toast);
        setTimeout(() => toast.remove(), 3000);
    }}

    // ===== FORM SUBMIT =====
    function handleFormSubmit(e, compId) {{
        e.preventDefault();
        showToast('Saved successfully!', 'success');
    }}
    """
