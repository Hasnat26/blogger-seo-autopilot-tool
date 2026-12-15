# Setup (একবারই, ~২৫ মিনিট) — নিজের ল্যাপটপে করুন, অফিসের ল্যাপটপে নয়

**০. Private content repo:** GitHub-এ একটা **private** রিপো বানান, তাতে এই রিপোর `templates/content-repo/`-এর সব ফাইল কপি করুন। নিচের secret আর workflow সব ওই private রিপোতে — এই public রিপোতে কখনো নয়।

## ১. Google Cloud: Blogger API চালু করা
1. https://console.cloud.google.com → নতুন project (যেমন `blog-seo`)।
2. *APIs & Services → Library* → **Blogger API v3** → Enable।
3. *OAuth consent screen* → User type **External** → app name দিন, নিজের Gmail দিন → Scopes-এ কিছু না দিলেও চলবে → Save।
4. **গুরুত্বপূর্ণ:** Publishing status **"In production"** করুন (Publish app)। "Testing" থাকলে token ৭ দিনে বাতিল হয়ে যায় — আগের ChatGPT-পাইপলাইন সম্ভবত এই কারণেই নীরবে বন্ধ ছিল কি না, সেটাও খেয়াল করার মতো (অনুমান, যাচাই হয়নি)।
   - নিজের জন্য unverified app-এ সাইন-ইনের সময় "Google hasn't verified this app" দেখাবে → *Advanced → Go to … (unsafe)* — নিজের app, তাই ঠিক আছে।
5. *Credentials → Create credentials → OAuth client ID → Desktop app* → JSON ডাউনলোড (`client_secret.json`)। **এটা কখনো GitHub-এ দেবেন না।**

## ২. Refresh token নেওয়া
```bash
pip install "blogger-seo-autopilot[auth] @ git+https://github.com/Hasnat26/blogger-seo-autopilot-tool@v0.2.0"
seo-autopilot auth client_secret.json
```
ব্রাউজারে ব্লগের মালিক Google অ্যাকাউন্ট দিয়ে লগইন → টার্মিনালে ৩টা মান আসবে।

## ৩. Gemini API key
https://aistudio.google.com/apikey → *Create API key* (ফ্রি)।

## ৪. GitHub Secrets
**private** রিপো → *Settings → Secrets and variables → Actions → New repository secret*:

| Secret | মান |
|---|---|
| `BLOGGER_CLIENT_ID` | ধাপ ২ থেকে |
| `BLOGGER_CLIENT_SECRET` | ধাপ ২ থেকে |
| `BLOGGER_REFRESH_TOKEN` | ধাপ ২ থেকে |
| `GEMINI_API_KEY` | ধাপ ৩ থেকে |

`GEMINI_API_KEY` লাগবে শুধু সেই পোস্টের জন্য যার SEO `seo/overrides.yaml`-এ হাতে লেখা নেই।

(ঐচ্ছিক) *Variables* ট্যাবে `GEMINI_MODEL` — Google মডেলের নাম বদলালে শুধু এটা পাল্টালেই চলবে।

## ৫. প্রথম রান (কিছুই বদলাবে না)
*Actions → SEO autopilot → Run workflow → mode: plan*।
শেষ হলে রানের **Summary**-তে টেবিল দেখবেন, আর `plans/latest.md` / `plans/latest.json` রিপোতে commit হবে।

## ৬. রিভিউ ও apply
- `plans/latest.json` GitHub-এই এডিট করুন (পেনসিল আইকন): কোনো পোস্ট বাদ দিতে `"approve": false`, label বদলাতে `new_labels` এডিট (শুধু `config.yaml`-এর তালিকা থেকে)।
- তারপর *Run workflow → mode: apply*, **প্রথমবার `limit: 3`** দিন। ব্লগে ৩টা পোস্ট মিলিয়ে দেখুন, ঠিক থাকলে limit খালি রেখে আবার চালান — বাকিগুলো হবে, আগেরগুলো আর ছোঁবে না।
- শুধু label লেখা হবে; আগের অবস্থা `backups/`-এ থাকবে।
- সোমবারের স্বয়ংক্রিয় plan আপনার রিভিউ-চলা `latest.json` কখনো মুছবে না; নতুন plan আলাদা ফাইলে (`plans/plan-…json`) থাকবে।

## ৭. Search description (হাতে, একবার)
Blogger API এই ফিল্ড লিখতে দেয় না। `plans/latest.md`-এর "Search description" কলাম থেকে কপি করে:
Blogger → *Settings → Meta tags → Enable search description* চালু (একবার) → প্রতিটা পোস্ট এডিট → *Post settings → Search description* → পেস্ট → Update।

## ৮. নতুন গল্প প্রকাশ (লেখা মানুষের, প্রকাশ স্বয়ংক্রিয়)
1. গল্প `stories/` ফোল্ডারে `.md` ফাইল হিসেবে থাকবে (`stories/_template.md` দেখুন), শুরুতে `status: draft`।
2. চূড়ান্ত হলে GitHub-এ ফাইল খুলে ✏️ → `status: approved` → Commit (ফোন থেকেও হয়)।
3. *Publish approved stories* workflow নিজে চলবে → পোস্ট label-সহ ব্লগে যাবে → ফাইলে `post_id`/`url` লেখা হবে → একটা Issue খুলবে যেখানে search description কপি-পেস্টের জন্য রাখা।
4. ব্লগে যাওয়ার আগে নিজে দেখতে চাইলে `config.yaml`-এ `publish.as_draft: true` — তখন Blogger-এ draft হিসেবে তৈরি হবে, আপনি Publish চাপবেন।

## এরপর
প্রতি সোমবার নতুন (label-হীন) পোস্টের জন্য plan নিজে থেকে চলবে। রিভিউ করে apply চালাবেন। কোনো রান fail করলে রিপোতে Issue খুলে জানাবে।
