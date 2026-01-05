import aiohttp
import asyncio
from database import save_to_db, clear_students_by_year

API_URL = "https://student.bstu.uz/rest/v1/data/student-list"
TOKEN = "szfm4g6aDB0g6I-oh0iUamskyjs5Plfx"  # <-- tokeningizni shu yerga qo'ying

async def get_all_data_stream():
    """
    Talabalarni API dan yuklab, sahifa-sahifa bazaga saqlaydi.
    Har bir step yield qilinadi.
    """
    headers = {
        "Authorization": f"Bearer {TOKEN}",
        "Accept": "application/json",
        "Content-Type": "application/json"
    }

    yield "Ulanish o'rnatilmoqda..."

    async with aiohttp.ClientSession() as session:
        # 1. Bosh sahifa
        async with session.get(API_URL, params={"limit": 100}, headers=headers) as resp:
            if resp.status != 200:
                yield f"Xato: API ulanishda muammo (Status: {resp.status})"
                return

            init_json = await resp.json()
            pagination = init_json.get('data', {}).get('pagination', {})
            total_pages = pagination.get('pageCount', 1)
            total_items = pagination.get('totalCount', 0)
            yield f"Boshlandi: Jami {total_items} ta talaba ({total_pages} sahifa) aniqlandi."

        current_count = 0

        # Tozalash (latest year)
        if total_items > 0:
            last_year_raw = init_json['data']['items'][0].get("educationYear", {}).get("name", "")
            last_year = last_year_raw.split("/")[0] if last_year_raw else ""
            clear_students_by_year(last_year)

        # 2. Sahifa-sahifa
        for page in range(1, total_pages + 1):
            params = {"page": page, "limit": 100}
            try:
                async with session.get(API_URL, params=params, headers=headers) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        items = data.get('data', {}).get('items', [])
                        if items:
                            save_to_db(items)
                            current_count += len(items)
                            yield f"Yuklandi: {current_count} / {total_items}"
                        else:
                            yield f"Ogohlantirish: {page}-sahifa bo'sh"
                    else:
                        yield f"Xato: {page}-sahifa uzilish (Status: {resp.status})"
            except Exception as e:
                yield f"Xato: {page}-sahifa xato: {str(e)}"

            await asyncio.sleep(0.01)

    yield f"Tayyor: Jami {current_count} ta talaba bazaga saqlandi!"
