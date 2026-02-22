import requests
import smtplib
import os
import time
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from datetime import datetime, timedelta

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")
MAIL_ADDRESS = os.environ.get("MAIL_ADDRESS")
MAIL_PASSWORD = os.environ.get("MAIL_PASSWORD")
TO_ADDRESS = os.environ.get("TO_ADDRESS")

def fetch_producthunt():
    """Product Hunt GraphQL API'den bugünün ürünlerini çek"""
    yesterday = (datetime.utcnow() - timedelta(days=1)).strftime("%Y-%m-%d")
    today = datetime.utcnow().strftime("%Y-%m-%d")
    
    query = """
    {
      posts(order: VOTES, postedAfter: "%sT00:00:00Z", postedBefore: "%sT23:59:59Z", first: 10) {
        edges {
          node {
            name
            tagline
            description
            url
            votesCount
            website
            topics {
              edges {
                node {
                  name
                }
              }
            }
          }
        }
      }
    }
    """ % (yesterday, today)
    
    try:
        response = requests.post(
            "https://api.producthunt.com/v2/api/graphql",
            json={"query": query},
            headers={
                "Authorization": f"Bearer {os.environ.get('PRODUCTHUNT_TOKEN', '')}",
                "Content-Type": "application/json"
            },
            timeout=15
        )
        data = response.json()
        products = []
        for edge in data.get("data", {}).get("posts", {}).get("edges", []):
            node = edge["node"]
            topics = [t["node"]["name"] for t in node.get("topics", {}).get("edges", [])]
            products.append({
                "name": node.get("name"),
                "tagline": node.get("tagline"),
                "description": node.get("description", ""),
                "url": node.get("url"),
                "website": node.get("website", ""),
                "votes": node.get("votesCount", 0),
                "topics": topics
            })
        return products
    except Exception as e:
        print(f"Product Hunt hatasi: {e}")
        return []

def fetch_ycombinator():
    """YC'nin son şirketlerini çek"""
    try:
        response = requests.get(
            "https://api.ycombinator.com/v0.1/companies?batch=W25&limit=10",
            timeout=15
        )
        if response.status_code == 200:
            data = response.json()
            companies = []
            for c in data.get("companies", [])[:10]:
                companies.append({
                    "name": c.get("name"),
                    "description": c.get("one_liner", ""),
                    "long_desc": c.get("long_description", ""),
                    "url": c.get("website"),
                    "batch": c.get("batch")
                })
            return companies
    except Exception as e:
        print(f"YC hatasi: {e}")
    return []

def analyze_with_gemini(ph_products, yc_companies):
    """Google Gemini API ile analiz yap (ucretsiz)"""
    
    ph_text = "\n".join([
        f"- {p['name']}: {p['tagline']} | Oy: {p['votes']}" 
        for p in ph_products
    ]) or "Veri alinamadi"
    
    yc_text = "\n".join([
        f"- {c['name']} ({c['batch']}): {c['description']}"
        for c in yc_companies
    ]) or "Veri alinamadi"
    
    prompt = f"""Sen bir yazilim odakli startup analisti olarak gorev yapiyorsun. Asagidaki verileri analiz et ve Turkce rapor hazirla.

ONEMLI: Sadece yazilim, uygulama, web platformu, SaaS ve dijital urun kategorisindeki startuplara odaklan. Donanim, biyoteknoloji, enerji gibi yazilim disi startuplari kisa tut veya atla.

PRODUCT HUNT - GUNUN EN IYILERI:
{ph_text}

Y COMBINATOR - SON BATCH SIRKETLERI:
{yc_text}

Her yazilim/uygulama startupinun icin su bilgileri cikar:
1. Ne is yapiyor (2 cumle)
2. Hangi problemi cozuyor
3. Is modeli / para kazanma yontemi (freemium, abonelik, komisyon vb.)
4. Teknik acidan nasil calistigini tahmin et (web app, mobil app, API, eklenti vb.)
5. Turkiye'de benzeri var mi, varsa farki ne
6. Bir yazilimci olarak bu fikri Turkiye'ye uyarlasa nasil yapilabilir (kisa oneri)

En sona "GUNUN EN ILGINC FIRSATI" bolumu ekle. Turkiye pazarinda bir yazilimcinin gelistirebilecegi en uygun fikri sec, nedenini acikla ve nasil baslanabilecegini 2-3 cumleyle anlat.

ONEMLI: Yanitini SADECE duz metin olarak ver. HTML, Markdown veya herhangi bir bicimlendirme KULLANMA. Emoji KULLANMA. Basliklari buyuk harfle yaz ve aralara bos satir koy. Numarali liste kullan. Profesyonel, sade ve dogrudan bir dil kullan. Yapmacik veya abartili ifadelerden kacin."""

    for attempt in range(3):
        try:
            response = requests.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash-lite:generateContent?key={GEMINI_API_KEY}",
                headers={"Content-Type": "application/json"},
                json={
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {
                        "temperature": 0.7,
                        "maxOutputTokens": 4096
                    }
                },
                timeout=90
            )
            data = response.json()
            
            if "error" in data:
                error_msg = data["error"].get("message", "Bilinmeyen hata")
                print(f"Gemini API hata (deneme {attempt+1}/3): {error_msg}")
                if attempt < 2:
                    wait = (attempt + 1) * 10
                    print(f"{wait} saniye bekleniyor...")
                    time.sleep(wait)
                    continue
                return f"API hatasi: {error_msg}"
            
            return data["candidates"][0]["content"]["parts"][0]["text"]
        except Exception as e:
            print(f"Gemini API hatasi (deneme {attempt+1}/3): {e}")
            if attempt < 2:
                wait = (attempt + 1) * 10
                print(f"{wait} saniye bekleniyor...")
                time.sleep(wait)
            else:
                return "Analiz yapilamadi."
    return "Analiz yapilamadi."

def build_email_html(raw_analysis, ph_products, yc_companies):
    """Ham analiz metnini temiz HTML email sablonuna donustur"""
    today = datetime.now().strftime("%d.%m.%Y")
    
    # Product Hunt kartlari
    ph_cards = ""
    for i, p in enumerate(ph_products[:5]):
        link_html = ""
        if p.get("url"):
            link_html = f'<a href="{p["url"]}" style="color: #5a3ec8; font-size: 12px; text-decoration: none; font-weight: 600;">Product Hunt &rarr;</a>'
        if p.get("website"):
            link_html += f' &nbsp; <a href="{p["website"]}" style="color: #888; font-size: 12px; text-decoration: none;">Website &rarr;</a>'
        
        ph_cards += f"""
        <tr><td style="padding: 6px 0;">
            <table width="100%" cellpadding="0" cellspacing="0" style="background: #ffffff; border-radius: 8px; border: 1px solid #e0e0e0;">
                <tr><td style="padding: 16px 20px;">
                    <table width="100%" cellpadding="0" cellspacing="0">
                        <tr>
                            <td>
                                <span style="display: inline-block; background: #5a3ec8; color: white; font-size: 11px; font-weight: 700; padding: 2px 8px; border-radius: 4px;">{i+1}</span>
                                <span style="font-size: 16px; font-weight: 700; color: #1a1a1a; margin-left: 8px;">{p['name']}</span>
                            </td>
                            <td align="right">
                                <span style="background: #f0f0f0; color: #444; font-size: 12px; font-weight: 600; padding: 3px 10px; border-radius: 4px;">{p['votes']} oy</span>
                            </td>
                        </tr>
                        <tr><td colspan="2" style="padding-top: 6px; font-size: 13px; color: #555; line-height: 1.5;">{p['tagline']}</td></tr>
                        <tr><td colspan="2" style="padding-top: 8px;">{link_html}</td></tr>
                    </table>
                </td></tr>
            </table>
        </td></tr>"""
    
    # YC kartlari
    yc_cards = ""
    for c in yc_companies[:5]:
        link_html = ""
        if c.get("url"):
            link_html = f'<a href="{c["url"]}" style="color: #c75200; font-size: 12px; text-decoration: none; font-weight: 600;">Website &rarr;</a>'
        
        yc_cards += f"""
        <tr><td style="padding: 6px 0;">
            <table width="100%" cellpadding="0" cellspacing="0" style="background: #ffffff; border-radius: 8px; border: 1px solid #e0e0e0;">
                <tr><td style="padding: 16px 20px;">
                    <table width="100%" cellpadding="0" cellspacing="0">
                        <tr>
                            <td>
                                <span style="display: inline-block; background: #e8600a; color: white; font-size: 11px; font-weight: 700; padding: 2px 8px; border-radius: 4px;">{c['batch']}</span>
                                <span style="font-size: 16px; font-weight: 700; color: #1a1a1a; margin-left: 8px;">{c['name']}</span>
                            </td>
                        </tr>
                        <tr><td style="padding-top: 6px; font-size: 13px; color: #555; line-height: 1.5;">{c['description']}</td></tr>
                        <tr><td style="padding-top: 8px;">{link_html}</td></tr>
                    </table>
                </td></tr>
            </table>
        </td></tr>"""

    # Analiz metnini HTML'e donustur
    analysis_html = ""
    for line in raw_analysis.split("\n"):
        line = line.strip()
        if not line:
            analysis_html += '<div style="height: 12px;"></div>'
            continue
        
        upper_line = line.upper()
        
        # "Gunun en ilginc firsati" ozel kutusu
        if "GUNUN EN ILGINC" in upper_line or "GÜNÜN EN İLGİNÇ" in upper_line or "EN ILGINC FIRSAT" in upper_line or "EN İLGİNÇ FIRSAT" in upper_line:
            analysis_html += f"""
            <table width="100%" cellpadding="0" cellspacing="0" style="margin: 20px 0 12px 0; background: #fdf6ec; border-radius: 8px; border-left: 4px solid #e8600a;">
                <tr><td style="padding: 16px 20px;">
                    <p style="margin: 0; font-size: 15px; font-weight: 700; color: #c75200;">{line}</p>
                </td></tr>
            </table>"""
        # Baslik satirlari
        elif upper_line.startswith("PRODUCT HUNT") or upper_line.startswith("Y COMBINATOR"):
            analysis_html += f'<h3 style="margin: 24px 0 8px 0; font-size: 14px; font-weight: 700; color: #1a1a1a; border-bottom: 1px solid #ddd; padding-bottom: 6px;">{line}</h3>'
        # Numarali liste
        elif line[0:1].isdigit() and "." in line[:4]:
            analysis_html += f'<p style="margin: 3px 0 3px 12px; font-size: 13px; color: #444; line-height: 1.6;">{line}</p>'
        # Madde isareti
        elif line.startswith("-") or line.startswith("•"):
            analysis_html += f'<p style="margin: 3px 0 3px 12px; font-size: 13px; color: #444; line-height: 1.6;">{line}</p>'
        # Ayirici
        elif line.startswith("---") or line.startswith("==="):
            analysis_html += '<hr style="border: none; border-top: 1px solid #eee; margin: 14px 0;">'
        else:
            # Startup ismi iceren satirlar
            is_startup_name = any(p['name'].upper() in upper_line for p in ph_products) or any(c['name'].upper() in upper_line for c in yc_companies)
            if is_startup_name and len(line) < 80:
                analysis_html += f'<p style="margin: 16px 0 4px 0; font-size: 14px; font-weight: 700; color: #1a1a1a;">{line}</p>'
            else:
                analysis_html += f'<p style="margin: 3px 0; font-size: 13px; color: #444; line-height: 1.6;">{line}</p>'

    html = f"""<!DOCTYPE html>
<html lang="tr">
<head><meta charset="UTF-8"></head>
<body style="margin: 0; padding: 0; background-color: #f4f4f4; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;">

<table width="100%" cellpadding="0" cellspacing="0" style="background-color: #f4f4f4; padding: 20px 0;">
<tr><td align="center">
<table width="600" cellpadding="0" cellspacing="0" style="max-width: 600px; width: 100%;">

    <!-- Header -->
    <tr><td style="background: #1a1a2e; border-radius: 8px 8px 0 0; padding: 32px 28px; text-align: center;">
        <h1 style="margin: 0 0 4px 0; font-size: 22px; font-weight: 700; color: #ffffff; letter-spacing: -0.3px;">Startup Radar</h1>
        <p style="margin: 0; font-size: 13px; color: #8b8fa3;">{today} / Gunluk Rapor</p>
    </td></tr>

    <!-- Stats -->
    <tr><td style="background: #ffffff; padding: 14px 28px; border-bottom: 1px solid #eee;">
        <table width="100%" cellpadding="0" cellspacing="0">
            <tr>
                <td align="center" width="50%" style="padding: 6px;">
                    <p style="margin: 0; font-size: 22px; font-weight: 700; color: #5a3ec8;">{len(ph_products)}</p>
                    <p style="margin: 2px 0 0 0; font-size: 11px; color: #888; text-transform: uppercase; letter-spacing: 0.5px;">Product Hunt</p>
                </td>
                <td align="center" width="50%" style="padding: 6px; border-left: 1px solid #eee;">
                    <p style="margin: 0; font-size: 22px; font-weight: 700; color: #e8600a;">{len(yc_companies)}</p>
                    <p style="margin: 2px 0 0 0; font-size: 11px; color: #888; text-transform: uppercase; letter-spacing: 0.5px;">Y Combinator</p>
                </td>
            </tr>
        </table>
    </td></tr>

    <!-- Product Hunt -->
    <tr><td style="background: #f9f9f9; padding: 24px 28px;">
        <h2 style="margin: 0 0 14px 0; font-size: 12px; font-weight: 700; color: #5a3ec8; text-transform: uppercase; letter-spacing: 1px;">Product Hunt — Gunun En Iyileri</h2>
        <table width="100%" cellpadding="0" cellspacing="0">
            {ph_cards}
        </table>
    </td></tr>

    <!-- YC -->
    <tr><td style="background: #f9f9f9; padding: 24px 28px; border-top: 1px solid #eee;">
        <h2 style="margin: 0 0 14px 0; font-size: 12px; font-weight: 700; color: #e8600a; text-transform: uppercase; letter-spacing: 1px;">Y Combinator — Son Batch</h2>
        <table width="100%" cellpadding="0" cellspacing="0">
            {yc_cards}
        </table>
    </td></tr>

    <!-- Analiz -->
    <tr><td style="background: #ffffff; padding: 28px; border-top: 2px solid #5a3ec8;">
        <h2 style="margin: 0 0 16px 0; font-size: 12px; font-weight: 700; color: #5a3ec8; text-transform: uppercase; letter-spacing: 1px;">Analiz</h2>
        {analysis_html}
    </td></tr>

    <!-- Footer -->
    <tr><td style="background: #1a1a2e; border-radius: 0 0 8px 8px; padding: 20px 28px; text-align: center;">
        <p style="margin: 0; font-size: 11px; color: #666;">Startup Radar / Otomatik rapor</p>
    </td></tr>

</table>
</td></tr>
</table>

</body>
</html>"""
    return html

def send_email(html_content):
    """Gmail SMTP ile mail gonder"""
    today = datetime.now().strftime("%d.%m.%Y")
    
    msg = MIMEMultipart("alternative")
    msg["Subject"] = f"Startup Radar — {today}"
    msg["From"] = MAIL_ADDRESS
    msg["To"] = TO_ADDRESS
    msg.attach(MIMEText(html_content, "html", "utf-8"))
    
    with smtplib.SMTP("smtp.gmail.com", 587) as server:
        server.starttls()
        server.login(MAIL_ADDRESS, MAIL_PASSWORD)
        server.sendmail(MAIL_ADDRESS, TO_ADDRESS, msg.as_string())
    
    print(f"Mail gonderildi: {TO_ADDRESS}")

def main():
    print("Veriler cekiliyor...")
    ph_products = fetch_producthunt()
    yc_companies = fetch_ycombinator()
    
    print(f"Product Hunt: {len(ph_products)} urun")
    print(f"YC: {len(yc_companies)} sirket")
    
    print("Gemini analiz yapiyor...")
    raw_analysis = analyze_with_gemini(ph_products, yc_companies)
    
    print("Email hazirlaniyor...")
    html_email = build_email_html(raw_analysis, ph_products, yc_companies)
    
    print("Mail gonderiliyor...")
    send_email(html_email)

if __name__ == "__main__":
    main()
