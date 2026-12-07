"""Adeptiq schema. Session-independent: nothing here is tied to a semester."""
from datetime import datetime, timezone

from sqlalchemy import false as sa_false
from sqlalchemy.orm import deferred
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db


def now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


ROLES = ("super_admin", "college_admin", "teacher", "classroom_student", "self_student")
STAFF_ROLES = ("super_admin", "college_admin", "teacher")


class Tenant(db.Model):
    __tablename__ = "tenants"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    code = db.Column(db.String(40), unique=True, nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=now)

    def to_dict(self):
        return {"id": self.id, "name": self.name, "code": self.code, "is_active": self.is_active}


class User(db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(160), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    full_name = db.Column(db.String(120), nullable=False)
    role = db.Column(db.String(24), nullable=False, default="self_student")
    tenant_id = db.Column(db.Integer, db.ForeignKey("tenants.id"), nullable=True, index=True)  # NULL = independent
    avatar_url = db.Column(db.Text)
    theme_preference = db.Column(db.String(8), default="system", nullable=False)  # light | dark | system
    must_change_password = db.Column(db.Boolean, default=False, nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    timezone = db.Column(db.String(60), default="UTC")
    program = db.Column(db.String(120))
    bio = db.Column(db.Text)
    first_login_at = db.Column(db.DateTime)
    last_login_at = db.Column(db.DateTime)
    login_count = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=now)

    tenant = db.relationship("Tenant")

    def set_password(self, pw):
        self.password_hash = generate_password_hash(pw)

    def check_password(self, pw):
        return check_password_hash(self.password_hash, pw)

    def to_dict(self):
        return {
            "id": self.id, "email": self.email, "full_name": self.full_name, "role": self.role,
            "tenant_id": self.tenant_id, "tenant_name": self.tenant.name if self.tenant else None,
            "avatar_url": self.avatar_url, "theme_preference": self.theme_preference,
            "must_change_password": self.must_change_password, "timezone": self.timezone,
            "program": self.program, "bio": self.bio,
            "first_login_at": self.first_login_at.isoformat() if self.first_login_at else None,
            "last_login_at": self.last_login_at.isoformat() if self.last_login_at else None,
            "login_count": self.login_count, "is_active": self.is_active,
        }


class Course(db.Model):
    __tablename__ = "courses"
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    code = db.Column(db.String(30))
    description = db.Column(db.Text, default="")
    course_type = db.Column(db.String(12), nullable=False, default="self_paced")  # classroom | self_paced
    creator_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    tenant_id = db.Column(db.Integer, db.ForeignKey("tenants.id"), nullable=True, index=True)
    banner_style = db.Column(db.String(20), default="indigo")
    syllabus_json = db.Column(db.JSON, default=dict)
    share_code = db.Column(db.String(12), unique=True, index=True)
    is_public = db.Column(db.Boolean, default=False, nullable=False)
    forked_from_id = db.Column(db.Integer, db.ForeignKey("courses.id"))
    # Official institutional course link (all NULL for independent / legacy courses)
    subject_id = db.Column(db.Integer, db.ForeignKey("subjects.id"), nullable=True, index=True)
    class_id = db.Column(db.Integer, db.ForeignKey("school_classes.id"), nullable=True, index=True)
    academic_year_id = db.Column(db.Integer, db.ForeignKey("academic_years.id"), nullable=True, index=True)
    # draft -> in_review -> approved -> published (archived). Existing courses default to published.
    status = db.Column(db.String(12), nullable=False, default="published", server_default="published")
    current_version = db.Column(db.Integer, nullable=False, default=1, server_default="1")
    content_source = db.Column(db.String(16), nullable=False, default="manual", server_default="manual")  # manual | ai_generated | imported
    created_at = db.Column(db.DateTime, default=now)

    creator = db.relationship("User")
    modules = db.relationship("Module", backref="course", cascade="all, delete-orphan", order_by="Module.order_index")

    def to_dict(self, light=False):
        d = {
            "id": self.id, "title": self.title, "code": self.code, "description": self.description,
            "course_type": self.course_type, "creator_id": self.creator_id,
            "creator_name": self.creator.full_name if self.creator else None,
            "banner_style": self.banner_style, "share_code": self.share_code, "is_public": self.is_public,
            "tenant_id": self.tenant_id, "forked_from_id": self.forked_from_id,
            "subject_id": self.subject_id, "class_id": self.class_id, "academic_year_id": self.academic_year_id,
            "status": self.status, "current_version": self.current_version, "content_source": self.content_source,
        }
        if not light:
            d["syllabus"] = self.syllabus_json or {}
        return d


class Enrollment(db.Model):
    __tablename__ = "enrollments"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    course_id = db.Column(db.Integer, db.ForeignKey("courses.id"), nullable=False, index=True)
    progress_pct = db.Column(db.Float, default=0.0)
    status = db.Column(db.String(12), default="active")  # active | archived
    diagnostic_done = db.Column(db.Boolean, default=False)
    fast_track = db.Column(db.Boolean, default=False)
    last_accessed_at = db.Column(db.DateTime, default=now)
    last_lesson_id = db.Column(db.Integer)  # where "resume learning" should take the student
    created_at = db.Column(db.DateTime, default=now)
    __table_args__ = (db.UniqueConstraint("user_id", "course_id", name="uq_enroll"),)

    course = db.relationship("Course")


class Module(db.Model):
    __tablename__ = "modules"
    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True)
    title = db.Column(db.String(200), nullable=False)
    summary = db.Column(db.Text, default="")
    order_index = db.Column(db.Integer, default=0)
    estimated_hours = db.Column(db.Float, default=1.0)
    difficulty_level = db.Column(db.String(8), default="easy")
    lessons = db.relationship("Lesson", backref="module", cascade="all, delete-orphan", order_by="Lesson.order_index")


class Lesson(db.Model):
    __tablename__ = "lessons"
    id = db.Column(db.Integer, primary_key=True)
    module_id = db.Column(db.Integer, db.ForeignKey("modules.id", ondelete="CASCADE"), nullable=False, index=True)
    title = db.Column(db.String(200), nullable=False)
    content_md = db.Column(db.Text, default="")
    kind = db.Column(db.String(12), default="core")  # core | remedial | advanced
    difficulty_level = db.Column(db.String(8), default="easy")
    concept_tags = db.Column(db.JSON, default=list)
    order_index = db.Column(db.Integer, default=0)
    estimated_minutes = db.Column(db.Integer, default=20)
    flashcards = db.Column(db.JSON, default=list)
    cheat_sheet = db.Column(db.Text, default="")
    owner_user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True, index=True)  # NULL = shared course content
    # Hierarchy: Module > chapter (label) > Lesson = Topic > subtopic (child lesson via parent_id)
    chapter = db.Column(db.String(200), nullable=True)
    parent_id = db.Column(db.Integer, db.ForeignKey("lessons.id", ondelete="CASCADE"), nullable=True, index=True)


class LessonProgress(db.Model):
    __tablename__ = "lesson_progress"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    lesson_id = db.Column(db.Integer, db.ForeignKey("lessons.id", ondelete="CASCADE"), nullable=False)
    completed_at = db.Column(db.DateTime, default=now)
    __table_args__ = (db.UniqueConstraint("user_id", "lesson_id", name="uq_lp"),)


class Assessment(db.Model):
    __tablename__ = "assessments"
    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True)
    module_id = db.Column(db.Integer, db.ForeignKey("modules.id", ondelete="CASCADE"), nullable=True)
    title = db.Column(db.String(200), nullable=False)
    kind = db.Column(db.String(12), default="module")  # diagnostic | module | practice (all generated on demand, per learner)
    owner_user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True, index=True)  # per-learner adaptive content
    created_at = db.Column(db.DateTime, default=now)
    questions = db.relationship("Question", backref="assessment", cascade="all, delete-orphan")


class Question(db.Model):
    __tablename__ = "question_bank"
    id = db.Column(db.Integer, primary_key=True)
    assessment_id = db.Column(db.Integer, db.ForeignKey("assessments.id", ondelete="CASCADE"), nullable=False, index=True)
    concept_tag = db.Column(db.String(120), nullable=False, index=True)
    difficulty = db.Column(db.String(8), default="easy")  # easy | medium | hard
    prompt = db.Column(db.Text, nullable=False)
    options = db.Column(db.JSON, nullable=False)  # list[str]
    correct_index = db.Column(db.Integer, nullable=False)  # never sent to client before grading
    explanation = db.Column(db.Text, default="")
    hint = db.Column(db.Text, default="")
    qtype = db.Column(db.String(8), nullable=False, default="mcq", server_default="mcq")  # mcq | fill | match
    data = db.Column(db.JSON)  # fill: {"answers": [...]}; match: {"left", "right", "answer"}

    def public(self):
        from app.services import quizkit
        return quizkit.public_view(self)


class QuizAttempt(db.Model):
    __tablename__ = "quiz_attempts"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    assessment_id = db.Column(db.Integer, db.ForeignKey("assessments.id", ondelete="CASCADE"), nullable=False)
    score_pct = db.Column(db.Float, default=0.0)
    total_time_s = db.Column(db.Float, default=0.0)
    hints_used = db.Column(db.Integer, default=0)
    submitted_at = db.Column(db.DateTime, default=now)
    snapshot_json = db.Column(db.JSON)  # full review (questions, answers, explanations, weak topics) frozen at submit time
    responses = db.relationship("Response", backref="attempt", cascade="all, delete-orphan")


class Response(db.Model):
    __tablename__ = "responses"
    id = db.Column(db.Integer, primary_key=True)
    attempt_id = db.Column(db.Integer, db.ForeignKey("quiz_attempts.id", ondelete="CASCADE"), nullable=False)
    question_id = db.Column(db.Integer, db.ForeignKey("question_bank.id", ondelete="CASCADE"), nullable=False)
    chosen_index = db.Column(db.Integer)
    is_correct = db.Column(db.Boolean, default=False)
    time_s = db.Column(db.Float, default=0.0)
    used_hint = db.Column(db.Boolean, default=False)
    answer_json = db.Column(db.JSON)  # canonical answer for any question type


class KnowledgeState(db.Model):
    __tablename__ = "knowledge_states"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    course_id = db.Column(db.Integer, db.ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True)
    concept_tag = db.Column(db.String(120), nullable=False)
    mastery_probability = db.Column(db.Float, default=0.3)
    attempts_count = db.Column(db.Integer, default=0)
    correct_count = db.Column(db.Integer, default=0)
    next_review_due = db.Column(db.DateTime)
    updated_at = db.Column(db.DateTime, default=now, onupdate=now)
    __table_args__ = (db.UniqueConstraint("user_id", "course_id", "concept_tag", name="uq_ks"),)


class TimelineEvent(db.Model):
    __tablename__ = "timeline_events"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    course_id = db.Column(db.Integer, db.ForeignKey("courses.id", ondelete="CASCADE"), nullable=True)
    title = db.Column(db.String(200), nullable=False)
    # quiz | revision | remedial | assignment | personal | advanced
    event_type = db.Column(db.String(16), default="personal")
    due_date = db.Column(db.DateTime, nullable=False, index=True)
    status = db.Column(db.String(10), default="pending")  # pending | done
    ref_kind = db.Column(db.String(12))  # lesson | assessment
    ref_id = db.Column(db.Integer)
    note = db.Column(db.Text)  # assignment submission text
    created_at = db.Column(db.DateTime, default=now)

    course = db.relationship("Course")


class Notification(db.Model):
    __tablename__ = "notifications"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    text = db.Column(db.String(300), nullable=False)
    is_read = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=now)


class Batch(db.Model):
    __tablename__ = "batches"
    id = db.Column(db.Integer, primary_key=True)
    tenant_id = db.Column(db.Integer, db.ForeignKey("tenants.id"), nullable=False, index=True)
    name = db.Column(db.String(120), nullable=False)
    created_at = db.Column(db.DateTime, default=now)
    __table_args__ = (db.UniqueConstraint("tenant_id", "name", name="uq_batch"),)


class BatchMember(db.Model):
    __tablename__ = "batch_members"
    id = db.Column(db.Integer, primary_key=True)
    batch_id = db.Column(db.Integer, db.ForeignKey("batches.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    __table_args__ = (db.UniqueConstraint("batch_id", "user_id", name="uq_bm"),)


class Message(db.Model):
    __tablename__ = "messages"
    id = db.Column(db.Integer, primary_key=True)
    sender_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    recipient_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    body = db.Column(db.Text, nullable=False)
    is_read = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=now)


class Setting(db.Model):
    """Global platform settings (Super Admin)."""
    __tablename__ = "settings"
    key = db.Column(db.String(60), primary_key=True)
    value = db.Column(db.JSON)


# ---------------------------------------------------------------- academic structure
# College -> Academic Year -> Class -> Section -> Subject -> Teacher -> Students
# (all new tables; nothing above is altered, so existing databases upgrade via create_all)
class AcademicYear(db.Model):
    __tablename__ = "academic_years"
    id = db.Column(db.Integer, primary_key=True)
    tenant_id = db.Column(db.Integer, db.ForeignKey("tenants.id"), nullable=False, index=True)
    name = db.Column(db.String(30), nullable=False)  # e.g. 2025-26
    start_date = db.Column(db.Date)
    end_date = db.Column(db.Date)
    is_current = db.Column(db.Boolean, default=False, nullable=False)
    __table_args__ = (db.UniqueConstraint("tenant_id", "name", name="uq_year"),)


class SchoolClass(db.Model):
    __tablename__ = "school_classes"
    id = db.Column(db.Integer, primary_key=True)
    tenant_id = db.Column(db.Integer, db.ForeignKey("tenants.id"), nullable=False, index=True)
    academic_year_id = db.Column(db.Integer, db.ForeignKey("academic_years.id"), nullable=False, index=True)
    name = db.Column(db.String(120), nullable=False)  # e.g. BCA Semester 5
    created_at = db.Column(db.DateTime, default=now)
    __table_args__ = (db.UniqueConstraint("tenant_id", "academic_year_id", "name", name="uq_class"),)

    year = db.relationship("AcademicYear")
    sections = db.relationship("Section", backref="school_class", cascade="all, delete-orphan", order_by="Section.name")


class Section(db.Model):
    __tablename__ = "sections"
    id = db.Column(db.Integer, primary_key=True)
    class_id = db.Column(db.Integer, db.ForeignKey("school_classes.id", ondelete="CASCADE"), nullable=False, index=True)
    name = db.Column(db.String(30), nullable=False)
    __table_args__ = (db.UniqueConstraint("class_id", "name", name="uq_section"),)


class Subject(db.Model):
    __tablename__ = "subjects"
    id = db.Column(db.Integer, primary_key=True)
    tenant_id = db.Column(db.Integer, db.ForeignKey("tenants.id"), nullable=False, index=True)
    code = db.Column(db.String(30), nullable=False)
    name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, default="")
    semester = db.Column(db.Integer)
    __table_args__ = (db.UniqueConstraint("tenant_id", "code", name="uq_subject_code"),)


class ClassSubject(db.Model):
    __tablename__ = "class_subjects"
    id = db.Column(db.Integer, primary_key=True)
    class_id = db.Column(db.Integer, db.ForeignKey("school_classes.id", ondelete="CASCADE"), nullable=False, index=True)
    subject_id = db.Column(db.Integer, db.ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False, index=True)
    __table_args__ = (db.UniqueConstraint("class_id", "subject_id", name="uq_class_subject"),)


class TeacherAssignment(db.Model):
    """A teacher teaches a subject to a class (optionally only one section of it)."""
    __tablename__ = "teacher_assignments"
    id = db.Column(db.Integer, primary_key=True)
    teacher_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    subject_id = db.Column(db.Integer, db.ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False, index=True)
    class_id = db.Column(db.Integer, db.ForeignKey("school_classes.id", ondelete="CASCADE"), nullable=False, index=True)
    section_id = db.Column(db.Integer, db.ForeignKey("sections.id", ondelete="CASCADE"), nullable=True)
    created_at = db.Column(db.DateTime, default=now)
    # NULL section_id is not covered by this constraint in SQL, so the API also checks for duplicates.
    __table_args__ = (db.UniqueConstraint("teacher_id", "subject_id", "class_id", "section_id", name="uq_teacher_assign"),)

    teacher = db.relationship("User")
    subject = db.relationship("Subject")
    school_class = db.relationship("SchoolClass")
    section = db.relationship("Section")


class StudentPlacement(db.Model):
    """Which class (and section) a student belongs to in an academic year."""
    __tablename__ = "student_placements"
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    academic_year_id = db.Column(db.Integer, db.ForeignKey("academic_years.id"), nullable=False)
    class_id = db.Column(db.Integer, db.ForeignKey("school_classes.id", ondelete="CASCADE"), nullable=False, index=True)
    section_id = db.Column(db.Integer, db.ForeignKey("sections.id", ondelete="SET NULL"), nullable=True)
    created_at = db.Column(db.DateTime, default=now)
    __table_args__ = (db.UniqueConstraint("student_id", "academic_year_id", name="uq_placement"),)

    student = db.relationship("User")
    school_class = db.relationship("SchoolClass")
    section = db.relationship("Section")


class CourseVersion(db.Model):
    """Immutable snapshot of an official course, taken when it is approved/published or before a regenerate."""
    __tablename__ = "course_versions"
    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True)
    version_no = db.Column(db.Integer, nullable=False)
    status = db.Column(db.String(12), nullable=False, default="draft")
    note = db.Column(db.String(300), default="")
    snapshot_json = db.Column(db.JSON, nullable=False, default=dict)
    created_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    created_at = db.Column(db.DateTime, default=now)
    __table_args__ = (db.UniqueConstraint("course_id", "version_no", name="uq_course_version"),)


# ---------------------------------------------------------------- teacher content (class + subject scoped)
# Study materials and quizzes a teacher publishes for one subject of one class (optionally one section).
# Entirely separate from the course/adaptive tables, so the existing adaptive engine is untouched.
class StudyMaterial(db.Model):
    __tablename__ = "study_materials"
    id = db.Column(db.Integer, primary_key=True)
    teacher_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    subject_id = db.Column(db.Integer, db.ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False, index=True)
    class_id = db.Column(db.Integer, db.ForeignKey("school_classes.id", ondelete="CASCADE"), nullable=False, index=True)
    section_id = db.Column(db.Integer, db.ForeignKey("sections.id", ondelete="SET NULL"), nullable=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, default="")
    kind = db.Column(db.String(8), nullable=False, default="note")  # note | link | file
    body_text = db.Column(db.Text, default="")                      # kind=note (Markdown)
    url = db.Column(db.String(500))                                 # kind=link
    file_name = db.Column(db.String(255))                           # kind=file
    file_mime = db.Column(db.String(120))
    file_size = db.Column(db.Integer)
    file_data = deferred(db.Column(db.LargeBinary))                 # not loaded when listing
    created_at = db.Column(db.DateTime, default=now)

    teacher = db.relationship("User")


class ClassQuiz(db.Model):
    __tablename__ = "class_quizzes"
    id = db.Column(db.Integer, primary_key=True)
    teacher_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    subject_id = db.Column(db.Integer, db.ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False, index=True)
    class_id = db.Column(db.Integer, db.ForeignKey("school_classes.id", ondelete="CASCADE"), nullable=False, index=True)
    section_id = db.Column(db.Integer, db.ForeignKey("sections.id", ondelete="SET NULL"), nullable=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, default="")
    time_limit_min = db.Column(db.Integer)                          # NULL = untimed
    is_published = db.Column(db.Boolean, default=False, nullable=False)
    is_public = db.Column(db.Boolean, default=False, nullable=False, server_default=sa_false())  # anyone with the link
    public_token = db.Column(db.String(40), unique=True, index=True)
    created_at = db.Column(db.DateTime, default=now)

    teacher = db.relationship("User")
    questions = db.relationship("ClassQuizQuestion", backref="quiz", cascade="all, delete-orphan",
                                order_by="ClassQuizQuestion.id")


class ClassQuizQuestion(db.Model):
    __tablename__ = "class_quiz_questions"
    id = db.Column(db.Integer, primary_key=True)
    quiz_id = db.Column(db.Integer, db.ForeignKey("class_quizzes.id", ondelete="CASCADE"), nullable=False, index=True)
    order_index = db.Column(db.Integer, default=0)
    prompt = db.Column(db.Text, nullable=False)
    options = db.Column(db.JSON, nullable=False)                    # list[str]
    correct_index = db.Column(db.Integer, nullable=False)           # never sent to students before grading
    explanation = db.Column(db.Text, default="")
    source = db.Column(db.String(8), nullable=False, default="manual")  # manual | auto (internal only, never shown)
    qtype = db.Column(db.String(8), nullable=False, default="mcq", server_default="mcq")  # mcq | fill | match
    data = db.Column(db.JSON)
    topic = db.Column(db.String(120))  # used to report weak topics to the teacher

    def teacher_dict(self):
        d = {"id": self.id, "qtype": self.qtype or "mcq", "prompt": self.prompt, "options": self.options or [],
             "correct_index": self.correct_index, "explanation": self.explanation or "", "source": self.source,
             "topic": self.topic or ""}
        data = self.data or {}
        if self.qtype == "fill":
            d["answers"] = list(data.get("answers") or [])
        elif self.qtype == "match":
            left, right, key = data.get("left") or [], data.get("right") or [], data.get("answer") or []
            d["pairs"] = [{"left": left[k], "right": right[key[k]]} for k in range(min(len(left), len(key)))]
        return d

    def public(self):
        from app.services import quizkit
        return quizkit.public_view(self)


class ClassQuizAttempt(db.Model):
    __tablename__ = "class_quiz_attempts"
    id = db.Column(db.Integer, primary_key=True)
    quiz_id = db.Column(db.Integer, db.ForeignKey("class_quizzes.id", ondelete="CASCADE"), nullable=False, index=True)
    student_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    score_pct = db.Column(db.Float, default=0.0)
    correct_count = db.Column(db.Integer, default=0)
    total = db.Column(db.Integer, default=0)
    answers = db.Column(db.JSON, default=dict)                      # {question_id: chosen_index | null}
    time_s = db.Column(db.Float, default=0.0)
    submitted_at = db.Column(db.DateTime, default=now)
    snapshot_json = db.Column(db.JSON)

    student = db.relationship("User")


class PublicQuizAttempt(db.Model):
    """Someone who opened a teacher's public quiz link (no account, no enrolment needed)."""
    __tablename__ = "public_quiz_attempts"
    id = db.Column(db.Integer, primary_key=True)
    quiz_id = db.Column(db.Integer, db.ForeignKey("class_quizzes.id", ondelete="CASCADE"), nullable=False, index=True)
    participant_name = db.Column(db.String(120), nullable=False)
    details = db.Column(db.JSON, default=dict)                      # optional email / roll number / organisation
    result_token = db.Column(db.String(40), unique=True, nullable=False, index=True)
    score_pct = db.Column(db.Float, default=0.0)
    correct_count = db.Column(db.Integer, default=0)
    total = db.Column(db.Integer, default=0)
    time_s = db.Column(db.Float, default=0.0)
    snapshot_json = db.Column(db.JSON)
    submitted_at = db.Column(db.DateTime, default=now)


class AdaptiveNote(db.Model):
    """Per-learner explanation of a lesson at the depth that suits their current mastery (cached)."""
    __tablename__ = "adaptive_notes"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    lesson_id = db.Column(db.Integer, db.ForeignKey("lessons.id", ondelete="CASCADE"), nullable=False, index=True)
    level = db.Column(db.String(12), nullable=False)               # foundation | standard | advanced
    content_md = db.Column(db.Text, default="")
    created_at = db.Column(db.DateTime, default=now)
    __table_args__ = (db.UniqueConstraint("user_id", "lesson_id", "level", name="uq_adaptive_note"),)
