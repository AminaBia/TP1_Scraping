import requests
from bs4 import BeautifulSoup
import csv
import time
import os
from concurrent.futures import ThreadPoolExecutor, as_completed

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
}

# إعدادات الأداء
FETCH_ABSTRACTS = False      # اجعل True لجلب الملخصات (أبطأ)
MAX_WORKERS = 8              # عدد الخيوط لجلب الملخصات بالتوازي
SLEEP_BETWEEN_PAGES = 0.2    # تأخير بين صفحات القوائم
SLEEP_BETWEEN_ABS = 0.05     # تأخير بسيط داخل جلب الملخصات (عند الحاجة)

session = requests.Session()
session.headers.update(HEADERS)

def parse_list_page(html):
    soup = BeautifulSoup(html, "html.parser")
    dl = soup.find("dl")
    if not dl:
        return []
    dts = dl.find_all("dt")
    dds = dl.find_all("dd")
    items = []
    for dt, dd in zip(dts, dds):
        a_abs = dt.find("a", title="Abstract")
        link = "https://arxiv.org" + a_abs["href"] if a_abs and a_abs.get("href") else None
        title_div = dd.find("div", class_="list-title")
        title = title_div.get_text(strip=True).replace("Title:", "") if title_div else "N/A"
        authors_div = dd.find("div", class_="list-authors")
        authors = authors_div.get_text(strip=True).replace("Authors:", "") if authors_div else "N/A"
        items.append({"title": title, "authors": authors, "link": link})
    return items

def fetch_abstract(url):
    if not url:
        return "N/A"
    try:
        r = session.get(url, timeout=20)
        if r.status_code != 200:
            return "N/A"
        s = BeautifulSoup(r.text, "html.parser")
        b = s.find("blockquote", class_="abstract")
        time.sleep(SLEEP_BETWEEN_ABS)
        return b.get_text(strip=True).replace("Abstract:", "") if b else "N/A"
    except Exception:
        return "N/A"

def save_rows_incremental(rows, output_file):
    file_exists = os.path.isfile(output_file)
    with open(output_file, "a", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        if not file_exists:
            writer.writerow(["Title", "Authors", "Link", "Abstract"])
        for r in rows:
            writer.writerow([r["Title"], r["Authors"], r["Link"], r["Abstract"]])

def main():
    output_file = "arxiv_cs_papers_fast.csv"
    if os.path.exists(output_file):
        os.remove(output_file)

    for year in range(2020, 2021):
        for month in range(1, 13):
            ym = f"{year}-{month:02d}"
            url = f"https://arxiv.org/list/cs/{ym}?show=1000"
            print("جلب الصفحة:", url)
            try:
                resp = session.get(url, timeout=20)
            except Exception as e:
                print("خطأ في الاتصال:", e)
                continue
            if resp.status_code != 200:
                print("فشل في جلب الصفحة، الكود:", resp.status_code)
                continue

            items = parse_list_page(resp.text)
            print(f"Year-Month {ym}: عناصر = {len(items)}")
            if not items:
                time.sleep(SLEEP_BETWEEN_PAGES)
                continue

            rows_to_save = []
            if FETCH_ABSTRACTS:
                # جلب الملخصات بالتوازي
                with ThreadPoolExecutor(max_workers=MAX_WORKERS) as ex:
                    future_to_item = {ex.submit(fetch_abstract, it["link"]): it for it in items}
                    for fut in as_completed(future_to_item):
                        it = future_to_item[fut]
                        abstract = fut.result()
                        rows_to_save.append({
                            "Title": it["title"],
                            "Authors": it["authors"],
                            "Link": it["link"] or "N/A",
                            "Abstract": abstract
                        })
            else:
               
                for it in items:
                    rows_to_save.append({
                        "Title": it["title"],
                        "Authors": it["authors"],
                        "Link": it["link"] or "N/A",
                        "Abstract": "N/A"
                    })

            # حفظ تدريجي
            save_rows_incremental(rows_to_save, output_file)
            print("حفظ", len(rows_to_save), "صفوف مؤقتًا")
            time.sleep(SLEEP_BETWEEN_PAGES)

    print("انتهى التنفيذ. الملف:", os.path.abspath(output_file))

if __name__ == "__main__":
    main()
