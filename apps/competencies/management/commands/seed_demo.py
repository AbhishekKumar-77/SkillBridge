"""Management command to seed roles, competencies, iGOT courses, and demo users."""
import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction

from datetime import timedelta
from django.utils import timezone

from apps.accounts.models import User
from apps.assessments.models import LevelSource, UserCompetencyLevel
from apps.assessments.services import record_level
from apps.competencies.models import Competency, Role, RoleCompetency
from apps.courses.models import Course, CourseCompetency
from apps.jobs.models import JobPosting, JobSkillRequirement
from apps.quizzes.models import Quiz
from apps.quizzes.services import QuizGeneratorService


class Command(BaseCommand):
    help = "Load Mission Karmayogi competencies, roles, iGOT courses, and demo users."

    @transaction.atomic
    def handle(self, *args, **options):
        seed_path = Path(settings.BASE_DIR) / "seed" / "seed_data.json"
        with open(seed_path, "r", encoding="utf-8") as fh:
            data = json.load(fh)

        comp_map: dict[str, Competency] = {}
        for item in data["competencies"]:
            comp, _ = Competency.objects.update_or_create(
                name=item["name"],
                defaults={
                    "category": item["category"],
                    "icon": item["icon"],
                    "description": item["description"],
                },
            )
            comp_map[comp.name] = comp

        role_map: dict[str, Role] = {}
        for item in data["roles"]:
            role, _ = Role.objects.update_or_create(
                name=item["name"],
                defaults={"description": item["description"]},
            )
            role_map[role.name] = role
            for comp_name, req_level in item["requirements"].items():
                if comp_name in comp_map:
                    RoleCompetency.objects.update_or_create(
                        role=role,
                        competency=comp_map[comp_name],
                        defaults={"required_level": req_level},
                    )

        for item in data["courses"]:
            course, _ = Course.objects.update_or_create(
                title=item["title"],
                defaults={
                    "description": item["description"],
                    "provider": "iGOT Karmayogi",
                    "url": item["url"],
                    "duration_hours": item["duration_hours"],
                    "difficulty": item["difficulty"],
                    "is_active": True,
                },
            )
            for tag in item["competencies"]:
                comp = comp_map.get(tag["name"])
                if comp:
                    CourseCompetency.objects.update_or_create(
                        course=course,
                        competency=comp,
                        defaults={"level_covered": tag["level_covered"]},
                    )

        # Demo Users
        so_role = role_map.get("Section Officer (Central Secretariat)")
        it_role = role_map.get("IT & e-Governance Nodal Officer")
        pm_role = role_map.get("District Program Manager")

        demo_users = [
            {
                "username": "learner",
                "email": "learner@igot.gov.in",
                "first_name": "Aarav",
                "last_name": "Verma",
                "role_type": User.RoleType.LEARNER,
                "job_role": so_role,
                "department": "Ministry of Personnel",
                "designation": "Section Officer",
            },
            {
                "username": "learner_it",
                "email": "neha.it@igot.gov.in",
                "first_name": "Neha",
                "last_name": "Kulkarni",
                "role_type": User.RoleType.LEARNER,
                "job_role": it_role,
                "department": "MeitY",
                "designation": "Nodal Officer (e-Gov)",
            },
            {
                "username": "manager",
                "email": "manager@igot.gov.in",
                "first_name": "Rajesh",
                "last_name": "Nair",
                "role_type": User.RoleType.MANAGER,
                "job_role": pm_role,
                "department": "Ministry of Personnel",
                "designation": "Director (Capacity Building)",
            },
            {
                "username": "admin_user",
                "email": "admin@igot.gov.in",
                "first_name": "Priya",
                "last_name": "Menon",
                "role_type": User.RoleType.ADMIN,
                "job_role": pm_role,
                "department": "CBC Secretariat",
                "designation": "Platform Administrator",
                "is_staff": True,
                "is_superuser": True,
            },
        ]

        for u_data in demo_users:
            is_staff = u_data.pop("is_staff", False)
            is_superuser = u_data.pop("is_superuser", False)
            user, created = User.objects.get_or_create(
                username=u_data["username"],
                defaults=u_data,
            )
            if created:
                user.set_password("Demo@1234")
            else:
                for k, v in u_data.items():
                    setattr(user, k, v)
            user.is_staff = is_staff
            user.is_superuser = is_superuser
            user.save()

        # Seed sample initial levels for demo learners if they don't have any yet
        sample_levels = {
            "learner": {
                "Ethical Governance & Integrity": 3.0,
                "Citizen-Centric Communication": 2.0,
                "Digital Literacy & e-Office": 2.5,
                "Financial Management & GFR": 1.5,
                "RTI & Administrative Law": 2.0,
                "Project & Time Management": 3.0,
            },
            "learner_it": {
                "Digital Literacy & e-Office": 4.0,
                "Cybersecurity & Data Privacy": 2.0,
                "Data-Driven Policy Analysis": 2.5,
                "Project & Time Management": 3.0,
                "Citizen-Centric Communication": 3.0,
                "Ethical Governance & Integrity": 3.5,
            },
        }
        for uname, comp_scores in sample_levels.items():
            u = User.objects.filter(username=uname).first()
            if u and not UserCompetencyLevel.objects.filter(user=u).exists():
                for cname, lvl in comp_scores.items():
                    comp = comp_map.get(cname)
                    if comp:
                        record_level(u, comp, lvl, source=LevelSource.SELF)

        # Seed sample approved & draft quizzes if none exist
        if not Quiz.objects.exists():
            gen = QuizGeneratorService(api_key="")  # Deterministic offline bank for seed
            for cname, st in [
                ("RTI & Administrative Law", Quiz.Status.APPROVED),
                ("Financial Management & GFR", Quiz.Status.APPROVED),
                ("Python & Django Backend", Quiz.Status.APPROVED),
                ("Cybersecurity & Data Privacy", Quiz.Status.DRAFT),
            ]:
                if cname in comp_map:
                    gen.generate_quiz(comp_map[cname], difficulty=2, num_questions=3, status=st)

        # Seed sample Tech & Non-Tech Job Postings if none exist
        manager_user = User.objects.filter(username="manager").first()
        if manager_user and not JobPosting.objects.exists():
            today = timezone.localdate()
            sample_jobs = [
                {
                    "title": "Junior Full-Stack Django Engineer (Digital India)",
                    "organization": "National Informatics Centre (NIC / MeitY)",
                    "job_type": JobPosting.JobType.TECH,
                    "location": "New Delhi / Hybrid",
                    "experience_level": "0-2 Years",
                    "days_to_close": 12,
                    "description": "Build citizen-facing Django web portals, REST APIs, normalized SQL schemas, and secure cloud deployments.",
                    "skills": [
                        ("Python & Django Backend", 4, True),
                        ("SQL & Database Design", 4, True),
                        ("REST APIs & Microservices", 3, True),
                        ("Cloud & DevOps Basics", 3, False),
                        ("Cybersecurity & Data Privacy", 3, True),
                    ],
                },
                {
                    "title": "AI & Data Analytics Specialist (Policy Dashboards)",
                    "organization": "NITI Aayog / Data Governance Unit",
                    "job_type": JobPosting.JobType.TECH,
                    "location": "New Delhi",
                    "experience_level": "1-3 Years",
                    "days_to_close": 18,
                    "description": "Design KPI dashboards, NLP/TF-IDF pipelines, and SQL analytics to monitor national scheme outcomes.",
                    "skills": [
                        ("Data Analytics & Visualization", 4, True),
                        ("Data-Driven Policy Analysis", 4, True),
                        ("SQL & Database Design", 3, True),
                        ("Python & Django Backend", 3, False),
                    ],
                },
                {
                    "title": "Section Officer — RTI, Procurement & GFR Compliance",
                    "organization": "Ministry of Personnel & Public Grievances",
                    "job_type": JobPosting.JobType.NON_TECH,
                    "location": "New Delhi",
                    "experience_level": "2-5 Years",
                    "days_to_close": 9,
                    "description": "Lead Secretariat e-Office noting, timely RTI Act 2005 disposal, GeM procurement, and GFR 2017 expenditure compliance.",
                    "skills": [
                        ("RTI & Administrative Law", 5, True),
                        ("Financial Management & GFR", 4, True),
                        ("Public Procurement & GeM", 4, True),
                        ("Digital Literacy & e-Office", 4, False),
                        ("Ethical Governance & Integrity", 4, True),
                    ],
                },
                {
                    "title": "District Citizen Services & Grievance Coordinator",
                    "organization": "Department of Administrative Reforms",
                    "job_type": JobPosting.JobType.NON_TECH,
                    "location": "State / District HQ",
                    "experience_level": "1-4 Years",
                    "days_to_close": 25,
                    "description": "Coordinate district field teams, improve CPGRAMS citizen communication, and track project milestones.",
                    "skills": [
                        ("Citizen-Centric Communication", 5, True),
                        ("Leadership & Team Synergy", 4, True),
                        ("Project & Time Management", 4, True),
                        ("Ethical Governance & Integrity", 4, True),
                    ],
                },
            ]
            for jdata in sample_jobs:
                job = JobPosting.objects.create(
                    posted_by=manager_user,
                    title=jdata["title"],
                    organization=jdata["organization"],
                    job_type=jdata["job_type"],
                    location=jdata["location"],
                    experience_level=jdata["experience_level"],
                    closing_date=today + timedelta(days=jdata["days_to_close"]),
                    description=jdata["description"],
                    is_active=True,
                )
                for cname, req_lvl, mand in jdata["skills"]:
                    if cname in comp_map:
                        JobSkillRequirement.objects.create(
                            job=job,
                            competency=comp_map[cname],
                            required_level=req_lvl,
                            is_mandatory=mand,
                        )

        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded {len(comp_map)} competencies, {len(role_map)} roles, "
                f"{len(data['courses'])} iGOT courses, and {len(demo_users)} demo users."
            )
        )
