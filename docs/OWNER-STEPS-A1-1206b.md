# Owner steps - A1-1206b (6 Dec 2026) - fan funding + merge

Each step takes 2 minutes or less. Do them in this order. Everything else is already built.
Nothing was uploaded, published, bought or signed up for by Claude.

Why fan funding first: YouTube's own fan funding (memberships, Super Thanks) needs 500 subs +
3,000 watch hours. ToolDojo has 25 subs and 114 h, so **YouTube memberships, Super Thanks and Super
Chat are not available yet - there is nothing to switch on in Studio.** A tip page outside
YouTube is the only fan funding possible today.

**Status 6 Dec, 15:00 IST (A1c):** steps 1-3 and 5 are DONE - https://ko-fi.com/tooldojo is live,
and the ToolDojo channel link "Support the GPU tests" is published. Step 4 is done in code:
`support_url` is set on branch `growth-a1-1206b`, so the line is live from the first upload after
the merge (step 9). **Step 6 is NOT done** (the browser closed before Save). Steps 7-10 are open.

## 1. Create a Ko-fi page (2 min)

Recommendation: **Ko-fi**, free plan. Ko-fi takes 0% of one-off tips on the free plan (5% on
memberships and shop sales); PayPal or Stripe still charge their own processing fee, and the money
goes straight to your PayPal or Stripe account. Check Ko-fi's fee page and PayPal India's terms
when you sign up. No paid plan is needed.

1. Open https://ko-fi.com and choose **Start a page** -> sign in with Google.
2. Page name: `ToolDojo`. Page link: `ko-fi.com/tooldojo` (or the closest free one).
3. Skip shop, memberships and commissions for now (one-off tips only).

## 2. Connect payouts (2 min)

Ko-fi -> **Settings -> Payments** -> connect **PayPal** (or Stripe if Ko-fi offers it for India).
If PayPal asks why you receive international payments, choose the option for services
(online content). Nothing is charged to you.

## 3. Paste the page text (1 min)

Ko-fi -> **Edit page**. Copy these two fields exactly:

**Headline (short bio):**
```
Practical AI tool guides and real 8GB GPU tests
```

**About:**
```
ToolDojo makes free, practical guides to AI tools: what a tool does, how to install it,
and what it needs, read straight from its own documentation.

Next: "Will It Run on 8GB?" - AI models tested on a real RTX 3070 Ti 8GB, with every speed
and memory number taken from a saved test record. If a number was not measured, the video
says so.

Tips keep the guides free and pay for the time and hardware behind the GPU tests.
Nothing is locked behind a tip. Thank you.
```

**Thank-you message (after a tip):**
```
Thank you! Reply with the AI tool or model you want tested next on 8GB.
```

## 4. Send the link back (30 s)

Reply in the chat: `support url: https://ko-fi.com/tooldojo`.
A chat then sets `"support_url"` in `config.json` (one line). From the next video on, every
ToolDojo description ends with
`☕ Support the free guides and GPU tests: https://ko-fi.com/tooldojo` and the pinned comment
carries the same line. Until then nothing changes (the code is off while the field is empty).

## 5. Add the link to the channel header (1 min per channel)

YouTube Studio (ToolDojo account) -> **Customization -> Profile** (or Basic info) ->
**Links -> Add link**:
- Title: `Support the GPU tests`
- URL: your Ko-fi link

Chronicle Lane (optional, same steps, same Ko-fi page): title `Support Chronicle Lane`.
Skip Starward and World Mechanisms: their new renders are paused for 8 weeks.

## 6. One end screen on the video that earns 58% of the watch time (2 min) - NOT DONE YET

The gpu-unlock video `4MTEDi4MdnQ` is where most viewers are; an end screen turns some of them
into subscribers (475 to go for fan funding). End screens cannot be set through the API.

1. Open https://studio.youtube.com (ToolDojo account) -> **Content** -> click the title "Double Your AI Speed: gpu-unlock for GeForce RTX" (`4MTEDi4MdnQ`).
2. Left menu **Editor** -> on the **End screen** row click **+** (or the pencil) to open the end-screen editor.
3. Click **+ Element** -> **Subscribe** (it appears on the timeline in the last 20 s).
4. Click **+ Element** -> **Video** -> **Choose specific video** -> pick "gpu-unlock: RTX 20, 30, 40 on Linux?" (`HqDUpWRuh0A`).
5. Click **SAVE** (top right) and wait until "Saved" shows - only then close the tab.

Optional, Ko-fi (30 s): Ko-fi -> **Edit page** -> status / short bio line:
```
AI tool guides and real 8GB GPU tests
```
(37 characters.)

## 7. Pinned comment on the same video (1 min) - after step 4

Studio -> Comments on `4MTEDi4MdnQ` -> edit our pinned comment, add at the end:
```
Next on ToolDojo: AI models tested on a real 8GB GPU. Subscribe so you see the results.
☕ Support the GPU tests: https://ko-fi.com/tooldojo
```

## 8. Live chat message (30 s, when you are in a live)

Pin this in the live chat (Studio live control room -> chat -> your message -> Pin):
```
New here? Every tool on this board has a free guide on ToolDojo. Subscribe for practical AI tools tested on an 8GB GPU. ☕ Support: https://ko-fi.com/tooldojo
```
The on-screen subscribe line of the live is unchanged (a spoken money ask every 15 minutes
on a 25-subscriber channel costs more viewers than it earns).

## 9. Push and open the PR (2 min)

This branch contains A2 (`tool_first`) plus this work, already merged with today's main.
```
git -C E:/House/E/YOUTUBE/AI-PULSE-a1b push -u origin growth-a1-1206b
```
Then on GitHub open the PR **growth-a1-1206b -> main** and merge it (it replaces the A2 PR:
`growth-a2-1206` is fully inside it). Tests: see `docs/director-report-A1-1206b.md`.

## 10. After the merge (1 min)

Re-register the Monday report from the main checkout, so it no longer runs from the worktree:
```
cd E:\House\E\YOUTUBE\AI-PULSE
git checkout main
git pull
powershell -ExecutionPolicy Bypass -File scripts\monday_report.ps1 -Register -Out "E:\House\E\YOUTUBE\reports\monday"
```
(Only when no other chat is working in `E:\House\E\YOUTUBE\AI-PULSE`.)

## Still open from the plan (unchanged)

- Enable "YouTube Analytics API" in each clone's Google Cloud project (plan section 9 #4).
- Sign in to GitHub once on this PC (plan section 9 #6) - two-session live.
- "upload sleep" - stays pending: Chronicle Lane is not phone-verified for long uploads.
