import gradio as gr
from ytmusicapi import YTMusic
import subprocess
import os
import requests
import syncedlyrics
import base64

ytmusic = YTMusic()
YTDLP_PATH = r"E:\ytdlp\yt-dlp.exe"
HEADLESS_PLAYWRIGHT = os.getenv("PLAYWRIGHT_HEADLESS", "1").strip().lower() not in {"0", "false", "no"}

def search_songs(query):
    query = query.replace('\n', ' ').replace('•', ' ').strip()
    yield gr.update(choices=[], value=None), {}, "Searching on YouTube Music..."
    results = ytmusic.search(query, filter='songs')
    
    if not results:
        yield gr.update(choices=[], value=None), {}, "No results found."
        return
        
    choices = []
    state_data = {}
    for r in results[:10]:
        # 'videoId' might be missing in some results like top results, handle it properly
        video_id = r.get('videoId')
        if not video_id: 
            continue
        artists = ", ".join([a['name'] for a in r.get('artists', [])])
        title = r.get('title', 'Unknown Title')
        
        label = f"{title} - {artists} ({video_id})"
        choices.append(label)
        
        thumb_url = ""
        if 'thumbnails' in r and len(r['thumbnails']) > 0:
            thumb_url = r['thumbnails'][-1]['url']
            if '=w' in thumb_url:
                parts = thumb_url.split('=w')
                thumb_url = parts[0] + '=w1080-h1080'
                
        state_data[label] = {
            'video_id': video_id,            
            'title': title,
            'artists': artists,
            'thumb_url': thumb_url
        }
        
    if not choices:
        yield gr.update(choices=[], value=None), state_data, "No readable song URLs found."
        return
        
    yield gr.update(choices=choices, value=choices[0]), state_data, f"Found {len(choices)} results."

def download_song(selected_label, state_data):
    if not selected_label or not state_data or selected_label not in state_data:
        yield "Error: No song selected.", None, None, "", "", None, None
        return
        
    song_info = state_data[selected_label]
    video_id = song_info['video_id']
    title = song_info['title']
    artists = song_info['artists']
    thumb_url = song_info['thumb_url']
    url = f'https://music.youtube.com/watch?v={video_id}'
    
    yield f"Downloading: {title}...", None, None, title, artists, None, None
    
    safe_title = "".join([c for c in title if c.isalnum() or c in (' ', '-', '_')]).strip()
    if not safe_title: safe_title = "Unknown_Song"
    
    # Create project folder for the song
    song_dir = os.path.abspath(safe_title)
    os.makedirs(song_dir, exist_ok=True)
    
    filename_mp3 = os.path.join(song_dir, f"{safe_title}_{video_id}.mp3")
    filename_img = os.path.join(song_dir, f"{safe_title}_{video_id}.jpg")
    
    if thumb_url:
        try:
            img_data = requests.get(thumb_url).content
            with open(filename_img, 'wb') as handler:
                handler.write(img_data)
        except Exception as e:
            filename_img = None
    else:
        filename_img = None

    if os.path.exists(filename_mp3):
        try: os.remove(filename_mp3)
        except: pass
            
    cmd = [YTDLP_PATH, "-x", "--audio-format", "mp3", url, "-o", filename_mp3]
    
    try:
        subprocess.run(cmd, check=True, capture_output=True, text=True)
        if os.path.exists(filename_mp3):
            yield f"Successfully downloaded: {title}", filename_mp3, filename_img, title, artists, filename_img, song_dir
        else:
            yield "Error: File was not created.", None, filename_img, title, artists, filename_img, song_dir
    except subprocess.CalledProcessError as e:
        yield f"Error downloading:\n{e.stderr}", None, filename_img, title, artists, filename_img, song_dir

def fetch_lyrics(title, artists, song_dir):
    query = f"{title} {artists}"
    try:
        lrc = syncedlyrics.search(query)
        if lrc:
            # Save lyrics to file in the song folder
            lyrics_path = None
            if song_dir and os.path.exists(song_dir):
                lyrics_path = os.path.join(song_dir, "lyrics.lrc")
                with open(lyrics_path, "w", encoding="utf-8") as f:
                    f.write(lrc)
            return lrc, lyrics_path
        else:
            return f"No synced lyrics found for: {query}. Try searching manually.", None
    except Exception as e:
        return f"Error fetching lyrics: {str(e)}", None

# Playwright Python Script
async def automate_chatgpt(cover_path, prompt, title, song_dir):
    if not cover_path:
        yield None, "Error: No cover image selected. Please search/download a song first."
        return
        
    yield None, "Launching automated browser... (Note: You may need to log in manually the first time)"
    
    from playwright.async_api import async_playwright
    import os
    
    user_data_dir = os.path.abspath("chatgpt_local_profile")
    
    async with async_playwright() as p:
        # We launch a persistent context so session tokens exist across UI boots
        try:
            browser = await p.chromium.launch_persistent_context(
                user_data_dir,
                headless=HEADLESS_PLAYWRIGHT,
                args=["--disable-blink-features=AutomationControlled"]
            )
        except Exception as e:
            if "Opening in existing browser session" in str(e):
                fallback_dir = os.path.abspath("chatgpt_local_profile_fallback")
                browser = await p.chromium.launch_persistent_context(
                    fallback_dir,
                    headless=HEADLESS_PLAYWRIGHT,
                    args=["--disable-blink-features=AutomationControlled"]
                )
            else:
                raise
        page = await browser.new_page()
        
        yield None, "Navigating to ChatGPT..."
        await page.goto("https://chatgpt.com/")
        
        try:
            # Need to wait for either prompt or login logic
            chat_input = await page.wait_for_selector('div[id="prompt-textarea"]', timeout=30000)
        except:
            yield None, "Could not find ChatGPT input. Please ensure you stay logged in to ChatGPT in the automated browser, then try again."
            await browser.close()
            return
            
        yield None, "Uploading Original Cover..."
        file_input = await page.query_selector('input[type="file"]')
        if file_input:
            await file_input.set_input_files(cover_path)
        else:
            yield None, "Could not locate attachment button."
            await browser.close()
            return
            
        yield None, "Typing out prompt..."
        await page.wait_for_timeout(2000) 
        
        await chat_input.fill(prompt)
        await page.wait_for_timeout(1000)
        
        yield None, "Dispatching to ChatGPT..."
        # Find Send button and execute
        send_btn = await page.wait_for_selector('button[data-testid="send-button"]', state="visible")
        if send_btn:
            await send_btn.click()
        else:
            await page.keyboard.press("Enter")
            
        yield None, "Generating Image... (Wait 30~ seconds)"
        
        try:
            # Waiting for the generated image
            img_selector = 'img[alt^="Generated image:"]'
            await page.wait_for_selector(img_selector, timeout=90000)
            await page.wait_for_timeout(3000) # Give Dalle a sec to clear blobs
            
            yield None, "Extracting created masterpiece..."
            b64_data = await page.evaluate(f'''async () => {{
                const img = document.querySelector('{img_selector}');
                if (!img) return null;
                const res = await fetch(img.src);
                const blob = await res.blob();
                return new Promise((resolve) => {{
                    const reader = new FileReader();
                    reader.onloadend = () => resolve(reader.result);
                    reader.readAsDataURL(blob);
                }});
            }}''')
            
            if b64_data:
                header, encoded = b64_data.split(",", 1)
                file_ext = "png"
                if "webp" in header: file_ext = "webp"
                if "jpeg" in header or "jpg" in header: file_ext = "jpg"
                
                safe_title = "".join([c for c in title if c.isalnum() or c in (' ', '-', '_')]).strip() if title else "Background"
                
                if song_dir and os.path.exists(song_dir):
                    output_filename = os.path.join(song_dir, f"{safe_title}_16_9.{file_ext}")
                else:
                    output_filename = os.path.abspath(f"{safe_title}_16_9.{file_ext}")
                    
                with open(output_filename, "wb") as f:
                    f.write(base64.b64decode(encoded))
                    
                yield output_filename, f"Process Perfected! Check your generated 16:9 thumbnail at {output_filename}"
            else:
                yield None, "Failed to scrape raw image from OpenAI node."
        except Exception as e:
            yield None, f"Encountered Issue during Image Extract generation: {e}"
        finally:
            await page.wait_for_timeout(2000)
            await browser.close()

async def generate_yt_metadata(artist_en, title_en, custom_quote, lyrics_text, song_dir):
    if not artist_en or not title_en:
        yield "Error: Artist and Title must be provided for the prompt.", "Error", "Error", None, "Missing fields"
        return
        
    yield "Initializing ChatGPT for metadata generation...", "", "", None, "Starting automation..."
    
    quote = custom_quote.strip() if custom_quote else "li kayfham skoutek kayfham 9lbek"
    
    # Strip explicit timestamps and section headers from lyrics so ChatGPT just sees words
    import re
    clean_lyrics = ""
    if lyrics_text:
        clean_lyrics = re.sub(r'\[\d+:\d+\.\d+\]', '', lyrics_text)
        clean_lyrics = re.sub(r'\[.*?\]', '', clean_lyrics)
        
    prompt = f"""I need you to generate YouTube metadata for the song "{artist_en} - {title_en}".
I am going to provide the lyrics and a custom quote.

Here are the strict rules to follow:
1. BODY:
Start the body with EXACTLY 4 duplicated lines serving as the title. The format for each MUST be:
[ARTIST UPPERCASE] – [TITLE UPPERCASE] [Lyrics / Paroles] | [Artist in Arabic] – [Title in Arabic] (مع الكلمات)
(You will need to accurately translate/transliterate the artist and title to Arabic for the Arabic parts).

Then add standard disclaimers immediately after the 4 title lines:
Content belongs to its rightful owners. I do not claim ownership.
⌯⌲ For inquiries: kharrazia.business@gmail.com

Then add a line of hashtags related to the song, artist, Moroccan rap/pop culture, e.g. #moroccanrap #paroles #مع_الكلمات etc. (make sure to include #[artist]2026).

Then add these exact lines substituting the brackets correctly with English and Arabic details from the song:
[artist in english] [title in english] lyrics
[artist in english] [title in english] parole
[ARTIST IN UPPERCASE ENGLISH]
[TITLE IN UPPERCASE ENGLISH]
Lyrics
Paroles
كلمات
[Artist in Arabic]
[Title in Arabic]
مع الكلمات

Then add the quote exactly as provided: '{quote}' - el kharrazia

Then add:
LYRICS:

[Include the full lyrics here. Provide them line after line. Do NOT repeat sections. Do NOT include ANY [separators] or headers like [Chorus] or [Verse]. Just plain lyrics.]

2. TAGS:
Generate highly relevant comma-separated tags (both in Arabic and English) that include the most searched phrases from the lyrics and common variations of the artist/song name. NO tags should have timestamps. Do not number the tags. Ensure it is under the YouTube tag character limit.

Output format MUST be EXACTLY this structure with no markdown code blocks surrounding the text (just plain text):

===BODY===
[Your generated body here]

===TAGS===
[Your generated tags here]

LYRICS PROVIDED:
{clean_lyrics}"""

    from playwright.async_api import async_playwright
    import os

    user_data_dir = os.path.join(os.getcwd(), "chatgpt_local_profile")
    
    async with async_playwright() as p:
        browser = await p.chromium.launch_persistent_context(
            user_data_dir=user_data_dir,
            headless=HEADLESS_PLAYWRIGHT,
            args=["--start-maximized", "--disable-blink-features=AutomationControlled"]
        )
        page = browser.pages[0] if browser.pages else await browser.new_page()

        yield "Navigating to ChatGPT...", "", "", None, "Navigating..."
        await page.goto("https://chatgpt.com/")
        
        # Wait for input
        try:
            await page.wait_for_selector('div[id="prompt-textarea"]', timeout=30000)
        except Exception:
            yield "Failed to load ChatGPT.", "", "", None, "Error: ChatGPT prompt text area not found"
            await browser.close()
            return

        yield "Injecting Metadata instructions into ChatGPT prompt...", "", "", None, "Writing prompt..."
        
        await page.evaluate(f'''() => {{
            const el = document.getElementById("prompt-textarea");
            el.innerHTML = `<p>${{`{prompt}`.replace(/`/g, '\\\\`').replace(/\\n/g, '<br>')}}</p>`;
            el.dispatchEvent(new Event('input', {{ bubbles: true }}));
        }}''')
        
        await page.wait_for_timeout(1000)
        await page.keyboard.press("Enter")
        
        yield "Prompt sent! Letting ChatGPT cook... (Please wait)", "", "", None, "Waiting for response..."

        try:
            await page.wait_for_selector('div[data-message-author-role="assistant"]', timeout=30000)
            # Wait for the send button to reappear, indicating streaming is finished
            await page.wait_for_selector('button[data-testid="send-button"]:not([disabled])', state="visible", timeout=60000)
        except Exception:
            await page.wait_for_timeout(5000)

        yield "Extracting Answer...", "", "", None, "Reading ChatGPT output..."
        
        try:
            response_elements = await page.locator('div[data-message-author-role="assistant"]').all()
            if not response_elements:
                yield "No answer found.", "", "", None, "Failed to locate ChatGPT response."
                await browser.close()
                return
                
            chatgpt_response = await response_elements[-1].inner_text()
        except Exception as e:
            yield f"Error reading response: {e}", "", "", None, f"Error: {e}"
            await browser.close()
            return
            
        await browser.close()
        
        body = "Body extraction failed. Response format mismatch."
        tags = "Tags extraction failed. Response format mismatch."
        title_header = "Title extraction failed."
        
        if "===BODY===" in chatgpt_response and "===TAGS===" in chatgpt_response:
            parts = chatgpt_response.split("===TAGS===")
            tags = parts[1].strip()
            body_part = parts[0].split("===BODY===")[1].strip()
            body = body_part
            
            # Find the title (usually the first line that has [Lyrics)
            lines = [l.strip() for l in body.split('\n') if l.strip()]
            for l in lines:
                if "[Lyrics" in l or "(مع الكلمات)" in l:
                    title_header = l
                    break
                    
            file_path = None
            if song_dir and os.path.exists(song_dir):
                file_path = os.path.join(song_dir, "youtube_metadata.txt")
                with open(file_path, "w", encoding="utf-8") as f:
                     f.write(f"TITLE:\n{title_header}\n\nTAGS:\n{tags}\n\nBODY:\n{body}")
                     
            yield title_header, tags, body, file_path, "Metadata process fully completed!"
        else:
            yield "Structural Parsing Error", "Looked for ===BODY=== and ===TAGS=== but couldn't parse.", chatgpt_response, None, "Raw ChatGPT Response returned" 

# Build the Gradio interface
modern_css = """
:root {
    color-scheme: dark;
    --bg-0: #080a0f;
    --bg-1: #0d1118;
    --card: rgba(17, 21, 30, 0.88);
    --card-hover: rgba(21, 26, 38, 0.96);
    --border: rgba(255, 255, 255, 0.08);
    --border-strong: rgba(120, 216, 208, 0.34);
    --text: #f6f7fb;
    --muted: rgba(230, 235, 244, 0.68);
    --accent: #78d8d0;
    --accent-2: #8aa4ff;
}

.gradio-container {
    min-height: 100vh;
    background:
        radial-gradient(circle at 14% 12%, rgba(120, 216, 208, 0.16), transparent 26%),
        radial-gradient(circle at 88% 4%, rgba(138, 164, 255, 0.18), transparent 28%),
        linear-gradient(180deg, var(--bg-0) 0%, var(--bg-1) 100%);
    color: var(--text);
    font-family: "Segoe UI Variable", "Segoe UI", sans-serif;
}

.gradio-container::before {
    content: "";
    position: fixed;
    inset: 0;
    pointer-events: none;
    background-image: linear-gradient(rgba(255, 255, 255, 0.04) 1px, transparent 1px), linear-gradient(90deg, rgba(255, 255, 255, 0.04) 1px, transparent 1px);
    background-size: 40px 40px;
    opacity: 0.05;
}

.app-shell {
    max-width: 1320px;
    margin: 0 auto;
    padding: 1.25rem 1rem 2rem;
}

.page-kicker {
    margin: 0 0 0.35rem;
    color: var(--accent);
    text-transform: uppercase;
    letter-spacing: 0.24em;
    font-size: 0.72rem;
    font-weight: 700;
}

.page-title {
    margin: 0;
    font-size: clamp(2.2rem, 4vw, 3.4rem);
    font-weight: 780;
    letter-spacing: -0.05em;
    line-height: 1;
}

.page-subtitle {
    margin: 0.5rem 0 1.2rem;
    max-width: 72ch;
    color: var(--muted);
    font-size: 1rem;
}

.section-card {
    position: relative;
    overflow: hidden;
    border: 1px solid var(--border);
    border-radius: 28px;
    background: linear-gradient(180deg, rgba(18, 23, 34, 0.92), rgba(13, 17, 24, 0.9));
    backdrop-filter: blur(16px);
    box-shadow: 0 20px 70px rgba(0, 0, 0, 0.28);
    padding: 1.1rem 1.1rem 0.35rem;
    margin-bottom: 1rem;
    transition: transform 0.18s ease, border-color 0.18s ease, box-shadow 0.18s ease;
}

.section-card::after {
    content: "";
    position: absolute;
    inset: 0;
    background: radial-gradient(circle at top left, rgba(120, 216, 208, 0.09), transparent 36%);
    opacity: 0;
    transition: opacity 0.18s ease;
    pointer-events: none;
}

.section-card:hover {
    transform: translateY(-2px);
    border-color: rgba(138, 164, 255, 0.24);
    box-shadow: 0 30px 80px rgba(0, 0, 0, 0.34);
}

.section-card:hover::after {
    opacity: 1;
}

.section-title {
    margin: 0 0 0.35rem;
    font-size: 1.05rem;
    font-weight: 650;
    letter-spacing: 0.01em;
}

.section-copy {
    margin: 0 0 0.9rem;
    color: var(--muted);
    font-size: 0.95rem;
}

.section-card textarea,
.section-card input,
.section-card select {
    border-radius: 16px !important;
    background-color: rgba(255, 255, 255, 0.03) !important;
    border-color: rgba(255, 255, 255, 0.09) !important;
    transition: border-color 0.15s ease, box-shadow 0.15s ease, transform 0.15s ease;
}

.section-card button {
    border-radius: 16px !important;
    background: linear-gradient(180deg, rgba(26, 31, 44, 0.96), rgba(18, 23, 34, 0.96)) !important;
    color: var(--text) !important;
    border: 1px solid rgba(255, 255, 255, 0.1) !important;
    box-shadow: 0 12px 30px rgba(0, 0, 0, 0.18) !important;
    transition: transform 0.15s ease, border-color 0.15s ease, background 0.15s ease, box-shadow 0.15s ease;
}

.section-card button:hover {
    transform: translateY(-1px);
    border-color: rgba(120, 216, 208, 0.24) !important;
    box-shadow: 0 16px 34px rgba(0, 0, 0, 0.24) !important;
}

.section-card button.primary {
    background: linear-gradient(135deg, rgba(120, 216, 208, 0.95), rgba(138, 164, 255, 0.95)) !important;
    color: #071016 !important;
    border-color: transparent !important;
}

.section-card button.primary:hover {
    transform: translateY(-1px) scale(1.01);
    box-shadow: 0 18px 42px rgba(120, 216, 208, 0.18) !important;
}

.gradio-container .wrap {
    gap: 0.45rem;
}

.gradio-container .wrap .label,
.gradio-container .wrap .prose,
.gradio-container .prose {
    color: rgba(255, 255, 255, 0.86);
}

.section-card textarea:focus,
.section-card input:focus,
.section-card select:focus {
    border-color: rgba(120, 216, 208, 0.45) !important;
    box-shadow: 0 0 0 3px rgba(120, 216, 208, 0.12) !important;
}

#lyrics-picker {
    max-height: 320px;
    overflow-y: auto;
    padding-right: 0.25rem;
}

#lyrics-picker label {
    display: block;
    width: 100%;
    margin: 0.35rem 0;
    padding: 0.8rem 0.95rem;
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: 16px;
    background: rgba(255, 255, 255, 0.03);
    transition: background 0.15s ease, border-color 0.15s ease, transform 0.15s ease, box-shadow 0.15s ease;
    cursor: pointer;
}

#lyrics-picker label:hover {
    background: rgba(255, 255, 255, 0.06);
    border-color: rgba(120, 216, 208, 0.24);
    transform: translateY(-1px);
    box-shadow: 0 8px 20px rgba(0, 0, 0, 0.14);
}

#lyrics-picker label:has(input:checked) {
    background: linear-gradient(135deg, rgba(120, 216, 208, 0.15), rgba(138, 164, 255, 0.12));
    border-color: rgba(120, 216, 208, 0.5);
    box-shadow: inset 0 0 0 1px rgba(255, 255, 255, 0.02), 0 10px 24px rgba(0, 0, 0, 0.18);
}

.teleprompter textarea {
    font-size: 1.6rem !important;
    font-weight: 750 !important;
    line-height: 1.4 !important;
    text-align: center !important;
    padding: 1.5rem !important;
    color: var(--accent) !important;
    background: linear-gradient(180deg, rgba(8, 10, 15, 0.4), rgba(13, 17, 24, 0.6)) !important;
    border: 1px solid var(--border-strong) !important;
    box-shadow: inset 0 4px 20px rgba(0, 0, 0, 0.4) !important;
    border-radius: 20px !important;
}

.status-box textarea, .status-box input {
    color: var(--accent-2) !important;
    font-family: monospace !important;
    font-size: 0.85rem !important;
    background: transparent !important;
    border: none !important;
    box-shadow: none !important;
}

.sidebar {
    border-right: 1px solid var(--border);
    padding-right: 1rem;
}

.workspace {
    padding-left: 1rem;
}

.section-card button.play-btn {
    font-size: 1.1rem !important;
    font-weight: bold !important;
    padding: 0.75rem !important;
}

#lyrics-picker input[type="radio"] {
    display: none;
}

.section-card audio,
.section-card img {
    border-radius: 18px !important;
}

.section-card .gr-file,
.section-card .gr-image,
.section-card .gr-audio {
    margin-top: 0.25rem;
}
"""

with gr.Blocks(title="Lyrics Pipeline") as demo:
    gr.Markdown("### Automation studio", elem_classes=["page-kicker"])
    gr.Markdown("# Lyrics Pipeline", elem_classes=["page-title"])
    gr.Markdown("Search songs, fetch lyrics, and generate metadata in one clean flow.", elem_classes=["page-subtitle"])
    results_state = gr.State({})
    song_dir_state = gr.State()

    with gr.Column(elem_classes=["app-shell"]):
        with gr.Row():
            # LEFT SIDEBAR / CONTROLS
            with gr.Column(scale=4, elem_classes=["sidebar"]):
                with gr.Group(elem_classes=["section-card"]):
                    gr.Markdown("## 1. Song Source", elem_classes=["section-title"])
                    song_input = gr.Textbox(label="Song name", placeholder="e.g. SAVASHUIA TIF", container=False)
                    search_btn = gr.Button("Search", variant="primary")
                    song_dropdown = gr.Dropdown(label="Results", choices=[], interactive=True, container=False)
                    download_btn = gr.Button("Download Assets")
                    status_output = gr.Textbox(label="Status", interactive=False, elem_classes=["status-box"])
                    title_state = gr.Textbox(visible=False)
                    artists_state = gr.Textbox(visible=False)
                    cover_state = gr.Textbox(visible=False)

                with gr.Group(elem_classes=["section-card"]):
                    gr.Markdown("## 2. Lyrics & Background", elem_classes=["section-title"])
                    fetch_lyrics_btn = gr.Button("Find & Load Lyrics")
                    prompt_box = gr.Textbox(
                        label="Image Prompt", lines=3,
                        value="Take this image and generate a visually identical picture but with 16:9 based on it. Ensure there is NO TEXT at all in the output. keep the look and the feel, choose the dominant tone of color and embrace it in background and in fades, use touches of gold"
                    )
                    automate_btn = gr.Button("Generate Background")
                    playwright_status = gr.Textbox(label="Status", interactive=False, elem_classes=["status-box"])

                with gr.Group(elem_classes=["section-card"]):
                    gr.Markdown("## 3. YouTube Meta", elem_classes=["section-title"])
                    ar_en_artist = gr.Textbox(label="Artist", placeholder="e.g. Lartiste")
                    ar_en_title = gr.Textbox(label="Title", placeholder="e.g. Africallez")
                    quote_input = gr.Textbox(label="Quote", placeholder="e.g. li kayfham skoutek kayfham 9lbek")
                    generate_meta_btn = gr.Button("Generate Metadata")
                    meta_playwright_status = gr.Textbox(label="Status", interactive=False, elem_classes=["status-box"])

            # RIGHT MAIN WORKSPACE
            with gr.Column(scale=8, elem_classes=["workspace"]):
                with gr.Group(elem_classes=["section-card"]):
                    gr.Markdown("### Assets Preview", elem_classes=["section-title"])
                    audio_output = gr.Audio(label="Downloaded song", type="filepath")
                    with gr.Row():
                        image_output = gr.Image(label="Original Cover", type="filepath", scale=1)
                        final_bg_upload = gr.Image(label="Generated Background", type="filepath", scale=2)

                with gr.Group(elem_classes=["section-card"]):
                    gr.Markdown("### Sync Studio", elem_classes=["section-title"])
                    with gr.Row():
                        lyrics_lines_state = gr.State([])
                        current_line_idx = gr.State(0)

                        with gr.Column(scale=5):
                            current_line_box = gr.Textbox(label="Current line", interactive=False, elem_classes=["teleprompter"], lines=3)
                            with gr.Row():
                                prev_btn = gr.Button("◀ Previous", elem_classes=["play-btn"])
                                next_btn = gr.Button("Next ▶", elem_classes=["play-btn"])
                        with gr.Column(scale=7):
                            lyrics_listbox = gr.Radio(label="Interactive Lyrics List", choices=[], interactive=True, elem_id="lyrics-picker")

                with gr.Group(elem_classes=["section-card"]):
                    gr.Markdown("### Export Data", elem_classes=["section-title"])
                    with gr.Row():
                        with gr.Column(scale=1):
                            lyrics_output = gr.TextArea(label="Raw Lyrics Text", lines=9)
                            lyrics_file = gr.File(label="Lyrics file", interactive=False)
                        with gr.Column(scale=1):
                            meta_title_out = gr.Textbox(label="Output Title", interactive=False)
                            meta_tags_out = gr.TextArea(label="Output Tags", lines=2, interactive=False)
                            meta_body_out = gr.TextArea(label="Output Description", lines=5, interactive=False)
                            meta_file_out = gr.File(label="Metadata file", interactive=False)

    search_btn.click(
        fn=search_songs,
        inputs=song_input,
        outputs=[song_dropdown, results_state, status_output],
    )
    song_input.submit(
        fn=search_songs,
        inputs=song_input,
        outputs=[song_dropdown, results_state, status_output],
    )

    def update_metadata_fields(title, artists):
        return artists, title

    download_btn.click(
        fn=download_song,
        inputs=[song_dropdown, results_state],
        outputs=[status_output, audio_output, image_output, title_state, artists_state, cover_state, song_dir_state],
    ).then(
        fn=update_metadata_fields,
        inputs=[title_state, artists_state],
        outputs=[ar_en_artist, ar_en_title],
    )

    def load_copier(lyrics_text):
        if not lyrics_text:
            return [], 0, gr.update(value=""), gr.update(choices=[])
        import re
        cleaned = re.sub(r'\[\d+:\d+\.\d+\]', '', lyrics_text)
        cleaned = re.sub(r'\[.*?\]', '', cleaned)
        lines = [line.strip() for line in cleaned.split('\n') if line.strip()]
        if not lines:
            return [], 0, gr.update(value=""), gr.update(choices=[])
        choices = [f"{i}: {line}" for i, line in enumerate(lines)]
        return lines, 0, gr.update(value=lines[0]), gr.update(choices=choices, value=choices[0])

    fetch_lyrics_btn.click(
        fn=fetch_lyrics,
        inputs=[title_state, artists_state, song_dir_state],
        outputs=[lyrics_output, lyrics_file],
    ).then(
        fn=load_copier,
        inputs=[lyrics_output],
        outputs=[lyrics_lines_state, current_line_idx, current_line_box, lyrics_listbox],
    )

    automate_btn.click(
        fn=automate_chatgpt,
        inputs=[cover_state, prompt_box, title_state, song_dir_state],
        outputs=[final_bg_upload, playwright_status],
    )

    def load_copier(lyrics_text):
        if not lyrics_text:
            return [], 0, gr.update(value=""), gr.update(choices=[])
        import re
        cleaned = re.sub(r'\[\d+:\d+\.\d+\]', '', lyrics_text)
        cleaned = re.sub(r'\[.*?\]', '', cleaned)
        lines = [line.strip() for line in cleaned.split('\n') if line.strip()]
        if not lines:
            return [], 0, gr.update(value=""), gr.update(choices=[])
        choices = [f"{i}: {line}" for i, line in enumerate(lines)]
        return lines, 0, gr.update(value=lines[0]), gr.update(choices=choices, value=choices[0])

    def next_line(lines, idx):
        if not lines:
            return 0, gr.update(value=""), gr.update()
        idx = min(idx + 1, len(lines) - 1)
        return idx, gr.update(value=lines[idx]), gr.update(value=f"{idx}: {lines[idx]}")

    def prev_line(lines, idx):
        if not lines:
            return 0, gr.update(value=""), gr.update()
        idx = max(idx - 1, 0)
        return idx, gr.update(value=lines[idx]), gr.update(value=f"{idx}: {lines[idx]}")

    def jump_line(lines, choice):
        if not lines or not choice:
            return 0, gr.update(value=""), gr.update()
        try:
            val = choice.split(":")[0]
            idx = int(val)
        except Exception:
            idx = 0
        idx = max(0, min(idx, len(lines) - 1))
        return idx, gr.update(value=lines[idx]), gr.update(value=choice)

    load_lyrics_btn.click(
        fn=load_copier,
        inputs=[lyrics_output],
        outputs=[lyrics_lines_state, current_line_idx, current_line_box, lyrics_listbox],
    )

    next_btn.click(
        fn=next_line,
        inputs=[lyrics_lines_state, current_line_idx],
        outputs=[current_line_idx, current_line_box, lyrics_listbox],
    )

    prev_btn.click(
        fn=prev_line,
        inputs=[lyrics_lines_state, current_line_idx],
        outputs=[current_line_idx, current_line_box, lyrics_listbox],
    )

    lyrics_listbox.change(
        fn=jump_line,
        inputs=[lyrics_lines_state, lyrics_listbox],
        outputs=[current_line_idx, current_line_box, lyrics_listbox],
    )

    def update_metadata_fields(title, artists):
        return artists, title

    download_btn.click(
        fn=update_metadata_fields,
        inputs=[title_state, artists_state],
        outputs=[ar_en_artist, ar_en_title],
    )

    generate_meta_btn.click(
        fn=generate_yt_metadata,
        inputs=[ar_en_artist, ar_en_title, quote_input, lyrics_output, song_dir_state],
        outputs=[meta_title_out, meta_tags_out, meta_body_out, meta_file_out, meta_playwright_status],
    )

if __name__ == "__main__":
    demo.launch(server_port=7862, css=modern_css)
