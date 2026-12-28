# Lexi — Free Legal & Government Data Sources Reference

> **Purpose:** Single source of truth documenting **every free, live data source** selected for Lexi's Indian legal research tool-calling feature—what it provides, exact links, authentication, format, limitations, and multi-link failover chains.

---

## 1. Quick Summary Table

| # | Source Name | Category | Official Govt? | Format | Cost / Auth | Role in Lexi |
| --- | --- | --- | :---: | --- | --- | --- |
| 1 | **IndiaCode by eCourtsIndia** | Acts, Sections & Bare Laws | No (independent mirror) | JSON / Markdown / XML | **Free**, no API key | **Primary** — Statutes, sections & IPC↔BNS / CrPC↔BNSS / Evidence↔BSA mappings |
| 2 | **InsightLaw API** | Constitution, IPC & BNS | No (community API) | REST JSON | **Free**, no API key | **Secondary / Failover** — Backup for statutory text lookups |
| 3 | **RBI Notifications & Press Releases RSS** | Banking & Financial Law | **Yes** (Reserve Bank of India) | XML / RSS → JSON | **Free**, no API key | **Primary** — Live Master Directions, circulars, notifications & press releases |
| 4 | **SEBI Circulars & Orders RSS** | Securities & Corporate Law | **Yes** (SEBI) | XML / RSS → JSON | **Free**, no API key | **Primary** — Live circulars, press releases, orders & rulings |
| 5 | **TavilySearch** *(existing)* | Tax, GST, eGazette, Case Law & Fallback | No (3rd-party search) | JSON | Existing `TAVILY_API_KEY` | **Final Backup / Fallback** — Scoped to official `.gov.in` / `.nic.in` / `.org.in` domains |

---

## 2. Exact Source URLs

- **IndiaCode Mirror:** https://indiacode.ecourtsindia.com
- **InsightLaw API:** https://insightlaw.in
- **RBI Notifications RSS:** https://rbi.org.in/notifications_rss.xml
- **RBI Mobile Mirror RSS:** https://m.rbi.org.in/notifications_rss.xml
- **RBI Press Releases RSS:** https://rbi.org.in/pressreleases_rss.xml
- **SEBI Circulars RSS:** https://www.sebi.gov.in/sebirss.xml
- **Official Fallback Domains (Tavily `include_domains`):**
  `indiacode.nic.in`, `egazette.gov.in`, `sci.gov.in`, `ecourts.gov.in`, `judgments.ecourts.gov.in`, `incometaxindia.gov.in`, `cbic.gov.in`, `cbic-gst.gov.in`, `mca.gov.in`, `sebi.gov.in`, `rbi.org.in`, `legislative.gov.in`

---

## 3. Multi-Link Failover Chains

Whenever a link hits a **rate limit (`429`)**, **timeout**, **HTTP `4xx/5xx`**, **parse error**, or **empty result**, Lexi automatically tries the **next link in order**:

| Tool | Link 1 (Primary) | Link 2 (Backup) | Link 3 / Final Backup |
| --- | --- | --- | --- |
| `lookup_indian_statute` | `indiacode.ecourtsindia.com` | `insightlaw.in` | `tavily:official_indian_law` |
| `get_rbi_notifications` | `rbi.org.in/notifications_rss.xml` | `m.rbi.org.in/notifications_rss.xml` | `rbi.org.in/pressreleases_rss.xml` → `tavily:rbi.org.in` |
| `get_sebi_circulars` | `www.sebi.gov.in/sebirss.xml` | `tavily:sebi.gov.in` | — |

Every response envelope records `is_official_source`, `source_url_used`, `used_fallback`, and `attempted_sources`.

---

## 4. Honesty & Verification Note

- **RBI** (`rbi.org.in`, `m.rbi.org.in`) and **SEBI** (`sebi.gov.in`) feeds are **100% official regulator sources**.
- **IndiaCode by eCourtsIndia** and **InsightLaw** are **independent/community sources** (used because official `indiacode.nic.in` does not provide a free public REST API).
- Always cross-verify critical legal text against the official **Gazette of India** (https://egazette.gov.in) or **India Code** (https://www.indiacode.nic.in).

