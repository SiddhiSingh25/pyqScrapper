import re

from pymongo import ASCENDING, MongoClient

from config import DB_NAME, MONGO_URI


def _extract_name_words(name: str) -> list[str]:
    words = re.findall(r"[a-zA-Z0-9]+", (name or "").lower())
    return list(dict.fromkeys(words))


class PyqDatabase:
    def __init__(self):
        self.client = MongoClient(MONGO_URI)
        self.db = self.client[DB_NAME]
        self._create_indexes()

    def _create_indexes(self):
        self.db.courses.create_index([("shortName", ASCENDING)], unique=True)

        self.db.branches.create_index(
            [("courseId", ASCENDING), ("shortName", ASCENDING)],
            unique=True,
        )

        self.db.subjects.create_index([("slug", ASCENDING)], unique=True)

        self.db.curriculums.create_index(
            [
                ("courseId", ASCENDING),
                ("branchId", ASCENDING),
                ("subjectId", ASCENDING),
            ],
            unique=True,
        )

        self.db.fileAssets.create_index([("url", ASCENDING)], unique=True)

        self.db.questionPapers.create_index(
            [("fileAssetId", ASCENDING)],
            unique=True,
        )

    def upsert_course(self, course):
        short_name = (course.get("shortName") or course["slug"]).upper()

        self.db.courses.update_one(
            {"shortName": short_name},
            {
                "$set": {
                    "name": course["name"],
                    "shortName": short_name,
                }
            },
            upsert=True,
        )

        return self.db.courses.find_one({"shortName": short_name})["_id"]

    def upsert_branch(self, course_id, branch):
        short_name = (branch.get("shortName") or branch["slug"]).upper()

        self.db.branches.update_one(
            {"courseId": course_id, "shortName": short_name},
            {
                "$set": {
                    "courseId": course_id,
                    "name": branch["name"],
                    "shortName": short_name,
                }
            },
            upsert=True,
        )

        return self.db.branches.find_one(
            {"courseId": course_id, "shortName": short_name}
        )["_id"]

    def upsert_subject(self, subject):
        slug = subject["slug"]
        name = subject["name"]
        aliases = list(
            dict.fromkeys(
                [
                    *(subject.get("aliases") or []),
                    *_extract_name_words(name),
                ]
            )
        )

        update = {
            "$set": {
                "name": name,
                "slug": slug,
            }
        }
        if aliases:
            update["$addToSet"] = {"aliases": {"$each": aliases}}
        else:
            update["$setOnInsert"] = {"aliases": []}

        self.db.subjects.update_one({"slug": slug}, update, upsert=True)
        return self.db.subjects.find_one({"slug": slug})["_id"]

    def upsert_curriculum(
        self,
        course_id,
        subject_id,
        branch_id=None,
        subject_code=None,
    ):
        query = {
            "courseId": course_id,
            "branchId": branch_id,
            "subjectId": subject_id,
        }
        update = {"$set": dict(query)}
        if subject_code is not None:
            update["$set"]["subjectCode"] = subject_code
        else:
            update["$setOnInsert"] = {"subjectCode": None}

        self.db.curriculums.update_one(query, update, upsert=True)
        return self.db.curriculums.find_one(query)["_id"]

    def upsert_file_asset(self, url):
        if not url:
            return None

        self.db.fileAssets.update_one(
            {"url": url},
            {"$set": {"url": url}},
            upsert=True,
        )

        return self.db.fileAssets.find_one({"url": url})["_id"]

    def upsert_question_paper(self, curriculum_id, file_asset_id):
        if not curriculum_id or not file_asset_id:
            return None

        self.db.questionPapers.update_one(
            {"fileAssetId": file_asset_id},
            {
                "$set": {"fileAssetId": file_asset_id},
                "$addToSet": {"curriculumIds": curriculum_id},
            },
            upsert=True,
        )

        return self.db.questionPapers.find_one(
            {"fileAssetId": file_asset_id}
        )["_id"]

    def close(self):
        self.client.close()
