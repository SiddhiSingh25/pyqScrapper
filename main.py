import time

from config import COURSES
from db import PyqDatabase
from downloader import download_and_store_pyq
from http_client import create_session
from parsers import (
    extract_branches,
    extract_pyq_resource_id,
    extract_subjects,
)


def title_from_slug(slug: str) -> str:
    return slug.replace("-", " ").title()


def main():
    session = create_session()
    database = PyqDatabase()

    try:
        for course in COURSES:
            course_id = database.upsert_course(course)
            print(f"\nCourse: {course['name']} ({course['slug']})")

            branches = extract_branches(session, course["slug"])
            print(f"Branches found: {len(branches)}")

            for branch in branches:
                branch_id = database.upsert_branch(course_id, branch)
                print(f"  Branch: {branch['name']} ({branch['slug']})")

                subjects = extract_subjects(
                    session,
                    course["slug"],
                    branch["slug"],
                )

                print(f"    Subjects found: {len(subjects)}")

                for subject in subjects:
                    subject_name = title_from_slug(subject["slug"])

                    subject_id = database.upsert_subject(
                        {
                            "slug": subject["slug"],
                            "name": subject_name,
                        }
                    )

                    offering_id = database.upsert_offering(
                        course_id=course_id,
                        branch_id=branch_id,
                        subject_id=subject_id,
                        semester=subject["semester"],
                    )

                    try:
                        resource_id = extract_pyq_resource_id(
                            session,
                            subject["url"],
                        )
                    except Exception as error:
                        print(f"      PYQ lookup failed: {error}")
                        continue

                    if not resource_id:
                        print(
                            f"      No PYQ: {subject['slug']} "
                            f"(semester {subject['semester']})"
                        )
                        continue

                    try:
                        stored = download_and_store_pyq(
                            session=session,
                            resource_id=resource_id,
                            course_slug=course["slug"],
                            branch_slug=branch["slug"],
                            semester=subject["semester"],
                            subject_slug=subject["slug"],
                        )
                    except Exception as error:
                        print(f"      Download/upload failed: {error}")
                        continue

                    database.upsert_question_paper(
                        course_id=course_id,
                        branch_id=branch_id,
                        subject_id=subject_id,
                        offering_id=offering_id,
                        subject_name=subject_name,
                        semester=subject["semester"],
                        resource_id=resource_id,
                        local_pdf_path=stored["localPdfPath"],
                        cloudinary=stored["cloudinary"],
                    )

                    print(
                        f"      Saved: {subject['slug']} "
                        f"-> {stored['localPdfPath']}"
                    )

                    time.sleep(0.5)

    finally:
        database.close()
        session.close()


if __name__ == "__main__":
    main()
