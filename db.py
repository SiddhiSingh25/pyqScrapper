from datetime import datetime, timezone
import re

from pymongo import ASCENDING, MongoClient

from config import DB_NAME, MONGO_URI


def normalize(value: str) -> str:
    return re.sub(r"\s+", " ", (value or "").strip()).lower()


def now():
    return datetime.now(timezone.utc)


class PyqDatabase:
    def __init__(self):
        self.client = MongoClient(MONGO_URI)
        self.db = self.client[DB_NAME]
        self._create_indexes()

    def _create_indexes(self):
        self.db.courses.create_index([("slug", ASCENDING)], unique=True)

        self.db.branches.create_index(
            [("courseId", ASCENDING), ("slug", ASCENDING)],
            unique=True,
        )

        self.db.subjects.create_index([("slug", ASCENDING)], unique=True)

        self.db.subjectOfferings.create_index(
            [
                ("courseId", ASCENDING),
                ("branchId", ASCENDING),
                ("subjectId", ASCENDING),
                ("semester", ASCENDING),
            ],
            unique=True,
        )

        self.db.questionPapers.create_index(
            [("resourceId", ASCENDING)],
            unique=True,
            sparse=True,
        )

    def upsert_course(self, course):
        slug = course["slug"]

        self.db.courses.update_one(
            {"slug": slug},
            {
                "$set": {
                    "name": course["name"],
                    "normName": normalize(course["name"]),
                    "code": slug.upper(),
                    "codeNorm": normalize(slug),
                    "updatedAt": now(),
                },
                "$setOnInsert": {"createdAt": now()},
            },
            upsert=True,
        )

        return self.db.courses.find_one({"slug": slug})["_id"]

    def upsert_branch(self, course_id, branch):
        slug = branch["slug"]

        self.db.branches.update_one(
            {"courseId": course_id, "slug": slug},
            {
                "$set": {
                    "name": branch["name"],
                    "normName": normalize(branch["name"]),
                    "code": slug.upper(),
                    "codeNorm": normalize(slug),
                    "updatedAt": now(),
                },
                "$setOnInsert": {
                    "courseId": course_id,
                    "createdAt": now(),
                },
            },
            upsert=True,
        )

        return self.db.branches.find_one(
            {"courseId": course_id, "slug": slug}
        )["_id"]

    def upsert_subject(self, subject):
        slug = subject["slug"]
        name = subject["name"]
        name_norm = normalize(name)

        self.db.subjects.update_one(
            {"slug": slug},
            {
                "$set": {
                    "name": name,
                    "normName": name_norm,
                    "searchTokens": sorted(set(name_norm.split())),
                    "updatedAt": now(),
                },
                "$setOnInsert": {"createdAt": now()},
            },
            upsert=True,
        )

        return self.db.subjects.find_one({"slug": slug})["_id"]

    def upsert_offering(
        self,
        course_id,
        branch_id,
        subject_id,
        semester,
        subject_code=None,
    ):
        self.db.subjectOfferings.update_one(
            {
                "courseId": course_id,
                "branchId": branch_id,
                "subjectId": subject_id,
                "semester": semester,
            },
            {
                "$set": {
                    "subjectCode": subject_code,
                    "subjectCodeNorm": normalize(subject_code)
                    if subject_code
                    else None,
                    "updatedAt": now(),
                },
                "$setOnInsert": {
                    "courseId": course_id,
                    "branchId": branch_id,
                    "subjectId": subject_id,
                    "semester": semester,
                    "createdAt": now(),
                },
            },
            upsert=True,
        )

        return self.db.subjectOfferings.find_one(
            {
                "courseId": course_id,
                "branchId": branch_id,
                "subjectId": subject_id,
                "semester": semester,
            }
        )["_id"]

    def upsert_question_paper(
        self,
        course_id,
        branch_id,
        subject_id,
        offering_id,
        subject_name,
        semester,
        resource_id,
        local_pdf_path=None,
        cloudinary=None,
        year=None,
        session_name=None,
        exam_type="Regular",
        batch_id=None,
    ):
        if not resource_id:
            return None

        update = {
            "courseId": course_id,
            "branchId": branch_id,
            "subjectId": subject_id,
            "offeringId": offering_id,
            "subject": subject_name,
            "subjectNorm": normalize(subject_name),
            "semester": semester,
            "year": year,
            "session": session_name,
            "examType": exam_type,
            "batchId": batch_id,
            "status": "downloaded" if local_pdf_path else "pending",
            "updatedAt": now(),
        }

        if local_pdf_path:
            update["localPdfPath"] = local_pdf_path

        if cloudinary:
            update["cloudinary"] = cloudinary

        self.db.questionPapers.update_one(
            {"resourceId": resource_id},
            {
                "$set": update,
                "$setOnInsert": {
                    "resourceId": resource_id,
                    "createdAt": now(),
                },
            },
            upsert=True,
        )

        return self.db.questionPapers.find_one(
            {"resourceId": resource_id}
        )["_id"]

    def close(self):
        self.client.close()
