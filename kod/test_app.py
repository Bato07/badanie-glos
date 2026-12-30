# Automatyczny test aplikacji: przechodzi całe badanie z losowymi odpowiedziami
import asyncio, random, subprocess, sys, time, os
from playwright.async_api import async_playwright

URL = "http://localhost:8765/index.html?test=1" + (sys.argv[1] if len(sys.argv) > 1 else "")
OUT = "/tmp/apptest/downloads"
os.makedirs(OUT, exist_ok=True)


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path="/usr/bin/google-chrome", headless=True,
                                    args=["--autoplay-policy=no-user-gesture-required", "--no-sandbox"])
        ctx = await b.new_context(accept_downloads=True)
        page = await ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: errors.append("console:" + m.text) if m.type == "error" else None)
        downloads = []

        async def on_dl(d):
            path = os.path.join(OUT, d.suggested_filename)
            await d.save_as(path)
            downloads.append(path)
        page.on("download", lambda d: asyncio.ensure_future(on_dl(d)))

        await page.goto(URL)
        t0 = time.time(); steps = 0
        while time.time() - t0 < 500:
            await asyncio.sleep(0.25)
            html = await page.inner_html("body")
            if "Dziękuję za udział!" in html:
                break
            if await page.locator("select[name=wiek]").count():
                await page.select_option("select[name=wiek]", "25–34")
                await page.select_option("select[name=jezyk]", "polski")
                for n, v in [("it", "nie"), ("synteza", "3"), ("podejrzany_tel", "tak"), ("znajomosc_glosu", "0"), ("sluchawki", "nauszne")]:
                    await page.check(f"input[name={n}][value='{v}']")
                await page.click("#jspsych-survey-html-form-next"); steps += 1; continue
            if await page.locator("input[name=odsetek_ai]").count():
                await page.fill("textarea[name=strategia]", "oddech, intonacja; test, z przecinkiem")
                await page.fill("input[name=odsetek_ai]", "40")
                await page.check("input[name=utrudnienie][value='2']")
                await page.click("#jspsych-survey-html-form-next"); steps += 1; continue
            if await page.locator("#jspsych-survey-likert-next").count():
                for q in range(3):
                    await page.check(f"input[name=Q{q}][value='{random.randint(0, 4)}']")
                await page.click("#jspsych-survey-likert-next"); steps += 1; continue
            abtn = page.locator("#jspsych-audio-button-response-btngroup button")
            if await abtn.count():
                if await abtn.nth(0).is_enabled():
                    await abtn.nth(random.randint(0, 1)).click(); steps += 1
                continue
            btn = page.locator("#jspsych-html-button-response-btngroup button")
            if await btn.count():
                await btn.nth(0).click(); steps += 1; continue
        await asyncio.sleep(2)
        print("kroki:", steps, "| czas:", round(time.time() - t0), "s")
        print("koniec osiągnięty:", "Dziękuję za udział!" in await page.inner_html("body"))
        print("błędy:", errors[:10])
        print("pliki:", downloads)
        await b.close()

asyncio.run(main())
