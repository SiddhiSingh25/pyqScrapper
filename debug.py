from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

from config import BASE_URL
from http_client import create_session


SUBJECT_URL = (
    "https://aktunotes.in/btech/cse/3/"
    "computer-organization-architecture"
)


def main():
    session = create_session()
    response = session.get(SUBJECT_URL, timeout=(15, 45))
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")
    folder_name = urlparse(SUBJECT_URL).path.strip("/") + "/"

    print(f"Folder: {folder_name}")
    print(f"Page: {SUBJECT_URL}")
    print("PYQ resources listed on the page:")

    resource_count = 0

    for card in soup.find_all("div", class_="p-5"):
        category = card.find("div", class_="items-start")
        title = card.find("h3")

        if category is None or title is None:
            continue
        if "PYQ" not in category.get_text(" ", strip=True).upper():
            continue

        resource_count += 1
        category_text = category.get_text(" ", strip=True).upper()
        status = "FREE" if "FREE" in category_text else "LOCKED / PAID"
        download_link = card.find(
            "a",
            href=lambda href: href and "/api/download/" in href,
        )

        print(f"\n- {title.get_text(' ', strip=True)} [{status}]")
        if download_link is not None:
            print(f"  Resource URL: {urljoin(BASE_URL, download_link['href'])}")
        else:
            print("  No direct free resource URL is listed.")

    if resource_count == 0:
        print("No PYQ resources were found on the page.")

    print("\nNo files were downloaded and no local folders were created.")


if __name__ == "__main__":
    main()
