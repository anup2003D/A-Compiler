"""
Evaluation Dataset — 20 test prompts for benchmarking the AI Compiler.

Contains:
  - 10 real-world product prompts (realistic, well-specified)
  - 10 edge cases (vague, conflicting, incomplete, overloaded)
"""

# =============================================================================
# REAL-WORLD PRODUCT PROMPTS (10)
# =============================================================================

REAL_PROMPTS = [
    {
        "id": "real_01_crm",
        "category": "real",
        "name": "CRM System",
        "prompt": (
            "Build a CRM with login, contacts management, deals pipeline, "
            "dashboard with analytics, role-based access for admin and sales reps. "
            "Admins can see all contacts and analytics. Sales reps can only see "
            "their own contacts and deals. Include a premium plan with advanced "
            "reporting and export features."
        ),
    },
    {
        "id": "real_02_ecommerce",
        "category": "real",
        "name": "E-Commerce Platform",
        "prompt": (
            "Build an e-commerce platform with product catalog, shopping cart, "
            "checkout with payment processing, order tracking, and admin dashboard. "
            "Customers can browse products, add to cart, and place orders. "
            "Admins can manage products, view orders, and see revenue analytics. "
            "Include product categories, search, and inventory management."
        ),
    },
    {
        "id": "real_03_lms",
        "category": "real",
        "name": "Learning Management System",
        "prompt": (
            "Build a learning management system where instructors can create courses "
            "with modules and lessons. Students can enroll, track progress, and submit "
            "assignments. Include quizzes, certificates, and a student dashboard "
            "showing enrolled courses and completion rates. Admins can manage all "
            "users and see platform analytics."
        ),
    },
    {
        "id": "real_04_project_mgmt",
        "category": "real",
        "name": "Project Management Tool",
        "prompt": (
            "Build a project management tool like a simplified Asana. Teams can "
            "create projects, add tasks with deadlines and assignees, track status "
            "(todo, in-progress, done), and view a team dashboard. Include comments "
            "on tasks, file attachments, and notifications. Project managers can "
            "create projects and assign team members."
        ),
    },
    {
        "id": "real_05_hr_portal",
        "category": "real",
        "name": "HR Employee Portal",
        "prompt": (
            "Build an HR employee portal with employee directory, leave management, "
            "attendance tracking, and payroll information. Employees can view their "
            "profile, request leave, and see payslips. HR managers can approve leave "
            "requests, manage employee records, and generate reports. Include "
            "department-based organization."
        ),
    },
    {
        "id": "real_06_booking",
        "category": "real",
        "name": "Appointment Booking System",
        "prompt": (
            "Build an appointment booking system for a clinic. Patients can register, "
            "view available doctors, book appointments, and see their appointment "
            "history. Doctors can view their schedule and patient records. Admin can "
            "manage doctors, patients, and see booking analytics. Include time slots "
            "and email notifications."
        ),
    },
    {
        "id": "real_07_inventory",
        "category": "real",
        "name": "Inventory Management",
        "prompt": (
            "Build an inventory management system for a warehouse. Track products, "
            "stock levels, suppliers, and purchase orders. Include low-stock alerts, "
            "barcode scanning support, and reporting. Warehouse staff can update "
            "stock, managers can create purchase orders and view analytics."
        ),
    },
    {
        "id": "real_08_blog",
        "category": "real",
        "name": "Blog & CMS Platform",
        "prompt": (
            "Build a blog platform where authors can write and publish articles with "
            "rich text, images, and tags. Readers can browse, search, and comment on "
            "articles. Include categories, featured articles, and an admin panel for "
            "managing content and users. Authors can draft and publish their own "
            "articles. Editors can review and edit any article."
        ),
    },
    {
        "id": "real_09_saas_billing",
        "category": "real",
        "name": "SaaS Billing Dashboard",
        "prompt": (
            "Build a SaaS billing and subscription management platform. Companies "
            "can sign up, choose a plan (free, pro, enterprise), manage their "
            "subscription, view invoices, and update payment methods. Admin can see "
            "MRR, churn rate, active subscriptions, and revenue analytics. Include "
            "usage tracking and overage billing."
        ),
    },
    {
        "id": "real_10_helpdesk",
        "category": "real",
        "name": "Customer Support Helpdesk",
        "prompt": (
            "Build a customer support helpdesk system. Customers can submit tickets "
            "with a subject and description, track ticket status, and reply to "
            "support messages. Support agents can view assigned tickets, reply, and "
            "change status (open, in-progress, resolved). Managers can assign tickets, "
            "view agent performance, and see analytics like average resolution time."
        ),
    },
]

# =============================================================================
# EDGE CASE PROMPTS (10)
# =============================================================================

EDGE_CASE_PROMPTS = [
    {
        "id": "edge_01_vague",
        "category": "edge_case",
        "edge_type": "vague",
        "name": "Extremely Vague",
        "prompt": "Build me something for my business.",
    },
    {
        "id": "edge_02_conflicting",
        "category": "edge_case",
        "edge_type": "conflicting",
        "name": "Conflicting Requirements",
        "prompt": (
            "Build a free app that charges users a monthly subscription. "
            "It should be completely open with no login but also have "
            "role-based access control with admin permissions. "
            "The dashboard should show analytics but there should be no data collection."
        ),
    },
    {
        "id": "edge_03_minimal",
        "category": "edge_case",
        "edge_type": "incomplete",
        "name": "Ultra Minimal",
        "prompt": "A todo app.",
    },
    {
        "id": "edge_04_overloaded",
        "category": "edge_case",
        "edge_type": "overloaded",
        "name": "Feature Overload",
        "prompt": (
            "Build a platform with user management, social networking, "
            "e-commerce, video streaming, real-time chat, file storage, "
            "project management, CRM, billing, analytics, AI recommendations, "
            "push notifications, email campaigns, calendar scheduling, "
            "inventory management, HR management, customer support ticketing, "
            "blog publishing, forum discussions, and gamification with achievements. "
            "Include admin panel, API access, webhooks, SSO, multi-tenancy, "
            "and white-label support."
        ),
    },
    {
        "id": "edge_05_ambiguous_roles",
        "category": "edge_case",
        "edge_type": "ambiguous",
        "name": "Ambiguous Roles",
        "prompt": (
            "Build a marketplace where people can buy and sell things. "
            "Some users are both buyers and sellers. Make sure sellers "
            "can't buy their own products but buyers can also list items."
        ),
    },
    {
        "id": "edge_06_no_auth",
        "category": "edge_case",
        "edge_type": "incomplete",
        "name": "No Auth Mentioned",
        "prompt": (
            "Build a recipe sharing website where people can post recipes "
            "with ingredients and instructions. Other users can rate recipes "
            "and leave comments. Include search by ingredient and cuisine type."
        ),
    },
    {
        "id": "edge_07_technical_jargon",
        "category": "edge_case",
        "edge_type": "ambiguous",
        "name": "Technical Jargon Heavy",
        "prompt": (
            "Build a microservices-based event-driven CQRS system with "
            "eventual consistency, saga orchestration, and domain-driven "
            "aggregate boundaries. Include a BFF layer with GraphQL and "
            "Redis caching. Use RBAC with ABAC fallback."
        ),
    },
    {
        "id": "edge_08_non_english",
        "category": "edge_case",
        "edge_type": "ambiguous",
        "name": "Mixed Language",
        "prompt": (
            "Build a restaurant management app. Kunden können Tische reservieren "
            "und Essen bestellen. Le chef peut voir les commandes en cuisine. "
            "管理者はすべてのデータを見ることができます。"
        ),
    },
    {
        "id": "edge_09_contradictory_data",
        "category": "edge_case",
        "edge_type": "conflicting",
        "name": "Contradictory Data Model",
        "prompt": (
            "Build a system where each user has exactly one profile but also "
            "multiple profiles for different organizations. Each organization "
            "has one owner but ownership can be shared among multiple users. "
            "Products belong to categories but categories don't exist as entities."
        ),
    },
    {
        "id": "edge_10_empty_ish",
        "category": "edge_case",
        "edge_type": "vague",
        "name": "Nearly Empty",
        "prompt": "App.",
    },
]

# Combined dataset
ALL_PROMPTS = REAL_PROMPTS + EDGE_CASE_PROMPTS


def get_all_prompts() -> list[dict]:
    """Return all 20 test prompts."""
    return ALL_PROMPTS


def get_real_prompts() -> list[dict]:
    """Return the 10 real-world product prompts."""
    return REAL_PROMPTS


def get_edge_case_prompts() -> list[dict]:
    """Return the 10 edge case prompts."""
    return EDGE_CASE_PROMPTS
