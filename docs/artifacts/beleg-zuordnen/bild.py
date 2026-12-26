import sys, pathlib, asyncio
from playwright.async_api import async_playwright
async def main(d, namen):
    async with async_playwright() as p:
        b = await p.chromium.launch()
        s = await b.new_page(viewport={"width":1440,"height":900}, color_scheme="light")
        for n in namen:
            await s.set_viewport_size({"width":1440,"height":900})
            await s.goto(pathlib.Path(d, n + ".html").resolve().as_uri())
            await s.wait_for_timeout(300)
            h = await s.evaluate("document.documentElement.scrollHeight")
            await s.set_viewport_size({"width":1440,"height":max(900,h)})
            await s.wait_for_timeout(100)
            await s.screenshot(path=str(pathlib.Path(d, n + ".png")), full_page=False)
        await b.close()
asyncio.run(main(sys.argv[1], sys.argv[2:]))
