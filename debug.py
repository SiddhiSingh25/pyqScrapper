# debug_subjects.py
from http_client import create_session
from parsers import extract_subjects, extract_pyq_resource_id


session = create_session()

subjects = extract_subjects(
    session=session,
    course_slug="btech",
    branch_slug="cse",
)

print("Total subjects:", len(subjects))
print("Checking PYQ for first 20 subjects...\n")

for subject in subjects[:20]:
    semester = subject["semester"]
    slug = subject["slug"]
    subject_url = subject["url"]

    try:
        resource_id = extract_pyq_resource_id(
            session=session,
            subject_url=subject_url,
        )

        if resource_id:
            print(
                f"PYQ FOUND | Semester {semester} | {slug} | "
                f"Resource ID: {resource_id}"
            )
        else:
            print(
                f"NO PYQ | Semester {semester} | {slug} | "
                f"URL: {subject_url}"
            )

    except Exception as error:
        print(
            f"ERROR | Semester {semester} | {slug} | "
            f"{type(error).__name__}: {error}"
        )