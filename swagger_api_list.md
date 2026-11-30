# AGROVERCITY API — Swagger Endpoint List

Source: live `openapi.json` (backend on :8000) — 1547 paths, 1794 operations. Generated 2026-11-28.

## AI Power (3)

- `POST` `/v1/ai-power/advisory/spray-window` — Classify Spray Window
- `POST` `/v1/ai-power/demand/forecast` — Forecast Demand
- `POST` `/v1/ai-power/trade/offer-score` — Score Trade Offers

## Superadmin - Farmer Modules (12)

- `PUT` `/api/v1/admin/farmer-modules/ads/{ad_id}/status` — Update Module Ad Status
- `PUT` `/api/v1/admin/farmer-modules/courses/{course_id}` — Update Module Course
- `POST` `/api/v1/admin/farmer-modules/mandi/rates/override` — Override Module Mandi Rates
- `POST` `/api/v1/admin/farmer-modules/media/publish` — Publish Module Media
- `GET` `/api/v1/admin/farmer-modules/overview` — Get Farmer Modules Overview
- `PUT` `/api/v1/admin/farmer-modules/referrals/campaign-rules` — Update Referral Campaign Rules
- `PUT` `/v1/admin/farmer-modules/ads/{ad_id}/status` — Update Module Ad Status
- `PUT` `/v1/admin/farmer-modules/courses/{course_id}` — Update Module Course
- `POST` `/v1/admin/farmer-modules/mandi/rates/override` — Override Module Mandi Rates
- `POST` `/v1/admin/farmer-modules/media/publish` — Publish Module Media
- `GET` `/v1/admin/farmer-modules/overview` — Get Farmer Modules Overview
- `PUT` `/v1/admin/farmer-modules/referrals/campaign-rules` — Update Referral Campaign Rules

## Superadmin - Farmers (142)

- `GET` `/api/v1/admin/farmers` — List Farmers
- `GET` `/api/v1/admin/farmers/` — List Farmers
- `GET` `/api/v1/admin/farmers/stats` — Get Farmer Stats
- `GET` `/api/v1/admin/farmers/{user_id}/activities` — Get Farmer Activities
- `GET` `/api/v1/admin/farmers/{user_id}/ads/activity` — Get Farmer Ads Activity
- `GET` `/api/v1/admin/farmers/{user_id}/advisory` — Get Farmer Advisory
- `GET` `/api/v1/admin/farmers/{user_id}/ai-analytics/decisions` — Get Farmer Ai Decisions
- `GET` `/api/v1/admin/farmers/{user_id}/ai-analytics/telemetry` — Get Farmer Ai Telemetry
- `GET` `/api/v1/admin/farmers/{user_id}/ai-scanner/scans` — Get Farmer Ai Scans
- `PUT` `/api/v1/admin/farmers/{user_id}/ai-scanner/scans/{scan_id}/review` — Review Farmer Ai Scan
- `POST` `/api/v1/admin/farmers/{user_id}/coins/adjust` — Adjust Farmer Coins
- `GET` `/api/v1/admin/farmers/{user_id}/coins/history` — Get Farmer Coins History
- `GET` `/api/v1/admin/farmers/{user_id}/common-5-summary` — Get Farmer Common 5 Summary
- `GET` `/api/v1/admin/farmers/{user_id}/common-features-360` — Get Farmer Common Features 360
- `GET` `/api/v1/admin/farmers/{user_id}/diary` — Get Farmer Diary
- `DELETE` `/api/v1/admin/farmers/{user_id}/diary/{entry_id}` — Delete Farmer Diary Entry
- `POST` `/api/v1/admin/farmers/{user_id}/impersonate` — Impersonate Farmer
- `GET` `/api/v1/admin/farmers/{user_id}/land-records` — Get Farmer Land Records
- `PUT` `/api/v1/admin/farmers/{user_id}/land-records/{doc_id}/verify` — Verify Farmer Land Record
- `GET` `/api/v1/admin/farmers/{user_id}/learning/activities` — Get Farmer Learning Activities
- `POST` `/api/v1/admin/farmers/{user_id}/learning/enrollments` — Manage Farmer Course Enrollment
- `GET` `/api/v1/admin/farmers/{user_id}/learning/overview` — Get Farmer Learning Overview
- `GET` `/api/v1/admin/farmers/{user_id}/lots` — Get Farmer Lots
- `DELETE` `/api/v1/admin/farmers/{user_id}/lots/{lot_id}` — Takedown Farmer Lot
- `GET` `/api/v1/admin/farmers/{user_id}/mall/activity` — Get Farmer Mall Activity
- `GET` `/api/v1/admin/farmers/{user_id}/mall/orders` — Get Farmer Mall Orders
- `POST` `/api/v1/admin/farmers/{user_id}/mall/orders/{order_id}/override` — Override Farmer Mall Order
- `GET` `/api/v1/admin/farmers/{user_id}/mandi/activity` — Get Farmer Mandi Activity
- `DELETE` `/api/v1/admin/farmers/{user_id}/media/comments/{comment_id}` — Moderate Farmer Comment
- `GET` `/api/v1/admin/farmers/{user_id}/media/engagement` — Get Farmer Media Engagement
- `GET` `/api/v1/admin/farmers/{user_id}/orders` — Get Farmer Orders
- `GET` `/api/v1/admin/farmers/{user_id}/payments/bank-accounts` — Get Farmer Bank Accounts
- `POST` `/api/v1/admin/farmers/{user_id}/payments/bank-accounts/{account_id}/verify` — Verify Farmer Bank Account
- `GET` `/api/v1/admin/farmers/{user_id}/payments/ledger` — Get Farmer Payments Transactions
- `GET` `/api/v1/admin/farmers/{user_id}/payments/overview` — Get Farmer Payments Overview
- `POST` `/api/v1/admin/farmers/{user_id}/payments/reconcile` — Reconcile Farmer Payment
- `GET` `/api/v1/admin/farmers/{user_id}/payments/settlements` — Get Farmer Payments Settlements
- `GET` `/api/v1/admin/farmers/{user_id}/payments/transactions` — Get Farmer Payments Transactions
- `GET` `/api/v1/admin/farmers/{user_id}/pnl/entries` — Get Farmer Pnl Entries
- `PATCH` `/api/v1/admin/farmers/{user_id}/pnl/entries/{entry_id}` — Update Farmer Pnl Entry
- `GET` `/api/v1/admin/farmers/{user_id}/pnl/summary` — Get Farmer Pnl Summary
- `PATCH` `/api/v1/admin/farmers/{user_id}/profile` — Update Farmer Profile
- `GET` `/api/v1/admin/farmers/{user_id}/ratings` — Get Farmer Ratings List
- `GET` `/api/v1/admin/farmers/{user_id}/ratings/list` — Get Farmer Ratings List
- `GET` `/api/v1/admin/farmers/{user_id}/ratings/overview` — Get Farmer Ratings Overview
- `GET` `/api/v1/admin/farmers/{user_id}/ratings/prompts` — Get Farmer Rating Prompts
- `DELETE` `/api/v1/admin/farmers/{user_id}/ratings/{review_id}` — Delete Farmer Review
- `PATCH` `/api/v1/admin/farmers/{user_id}/ratings/{review_id}/moderate` — Moderate Farmer Review
- `GET` `/api/v1/admin/farmers/{user_id}/referrals` — Get Farmer Referrals Invitees
- `GET` `/api/v1/admin/farmers/{user_id}/referrals/invitees` — Get Farmer Referrals Invitees
- `GET` `/api/v1/admin/farmers/{user_id}/referrals/overview` — Get Farmer Referrals Overview
- `GET` `/api/v1/admin/farmers/{user_id}/referrals/rewards-ledger` — Get Farmer Referrals Rewards Ledger
- `POST` `/api/v1/admin/farmers/{user_id}/referrals/{referral_id}/action` — Action Farmer Referral
- `POST` `/api/v1/admin/farmers/{user_id}/referrals/{referral_id}/moderate` — Action Farmer Referral
- `GET` `/api/v1/admin/farmers/{user_id}/saved-following/connections` — Get Farmer Saved Connections
- `GET` `/api/v1/admin/farmers/{user_id}/saved-following/overview` — Get Farmer Saved Following Overview
- `GET` `/api/v1/admin/farmers/{user_id}/saved-following/searches-and-alerts` — Get Farmer Searches And Alerts
- `GET` `/api/v1/admin/farmers/{user_id}/saved-following/wishlist` — Get Farmer Saved Wishlist
- `DELETE` `/api/v1/admin/farmers/{user_id}/saved-following/{category}/{item_id}` — Delete Farmer Saved Item
- `GET` `/api/v1/admin/farmers/{user_id}/schemes` — Get Farmer Schemes
- `POST` `/api/v1/admin/farmers/{user_id}/schemes/{scheme_id}/assist` — Assist Farmer Scheme Application
- `POST` `/api/v1/admin/farmers/{user_id}/status` — Update Farmer Status
- `GET` `/api/v1/admin/farmers/{user_id}/summary` — Get Farmer Summary
- `GET` `/api/v1/admin/farmers/{user_id}/trees` — Get Farmer Trees
- `PUT` `/api/v1/admin/farmers/{user_id}/trees/{tree_id}/verify` — Verify Farmer Tree
- `GET` `/api/v1/admin/farmers/{user_id}/vault/documents` — Get Farmer Vault Documents
- `POST` `/api/v1/admin/farmers/{user_id}/vault/documents` — Upload Farmer Vault Document
- `GET` `/api/v1/admin/farmers/{user_id}/vault/documents/{doc_id}/activity` — Get Farmer Vault Document Activity
- `PUT` `/api/v1/admin/farmers/{user_id}/vault/documents/{doc_id}/status` — Verify Farmer Vault Document
- `PUT` `/api/v1/admin/farmers/{user_id}/vault/documents/{doc_id}/verify` — Verify Farmer Vault Document
- `GET` `/api/v1/admin/farmers/{user_id}/vault/overview` — Get Farmer Vault Overview
- `GET` `/v1/admin/farmers` — List Farmers
- `GET` `/v1/admin/farmers/` — List Farmers
- `GET` `/v1/admin/farmers/stats` — Get Farmer Stats
- `GET` `/v1/admin/farmers/{user_id}/activities` — Get Farmer Activities
- `GET` `/v1/admin/farmers/{user_id}/ads/activity` — Get Farmer Ads Activity
- `GET` `/v1/admin/farmers/{user_id}/advisory` — Get Farmer Advisory
- `GET` `/v1/admin/farmers/{user_id}/ai-analytics/decisions` — Get Farmer Ai Decisions
- `GET` `/v1/admin/farmers/{user_id}/ai-analytics/telemetry` — Get Farmer Ai Telemetry
- `GET` `/v1/admin/farmers/{user_id}/ai-scanner/scans` — Get Farmer Ai Scans
- `PUT` `/v1/admin/farmers/{user_id}/ai-scanner/scans/{scan_id}/review` — Review Farmer Ai Scan
- `POST` `/v1/admin/farmers/{user_id}/coins/adjust` — Adjust Farmer Coins
- `GET` `/v1/admin/farmers/{user_id}/coins/history` — Get Farmer Coins History
- `GET` `/v1/admin/farmers/{user_id}/common-5-summary` — Get Farmer Common 5 Summary
- `GET` `/v1/admin/farmers/{user_id}/common-features-360` — Get Farmer Common Features 360
- `GET` `/v1/admin/farmers/{user_id}/diary` — Get Farmer Diary
- `DELETE` `/v1/admin/farmers/{user_id}/diary/{entry_id}` — Delete Farmer Diary Entry
- `POST` `/v1/admin/farmers/{user_id}/impersonate` — Impersonate Farmer
- `GET` `/v1/admin/farmers/{user_id}/land-records` — Get Farmer Land Records
- `PUT` `/v1/admin/farmers/{user_id}/land-records/{doc_id}/verify` — Verify Farmer Land Record
- `GET` `/v1/admin/farmers/{user_id}/learning/activities` — Get Farmer Learning Activities
- `POST` `/v1/admin/farmers/{user_id}/learning/enrollments` — Manage Farmer Course Enrollment
- `GET` `/v1/admin/farmers/{user_id}/learning/overview` — Get Farmer Learning Overview
- `GET` `/v1/admin/farmers/{user_id}/lots` — Get Farmer Lots
- `DELETE` `/v1/admin/farmers/{user_id}/lots/{lot_id}` — Takedown Farmer Lot
- `GET` `/v1/admin/farmers/{user_id}/mall/activity` — Get Farmer Mall Activity
- `GET` `/v1/admin/farmers/{user_id}/mall/orders` — Get Farmer Mall Orders
- `POST` `/v1/admin/farmers/{user_id}/mall/orders/{order_id}/override` — Override Farmer Mall Order
- `GET` `/v1/admin/farmers/{user_id}/mandi/activity` — Get Farmer Mandi Activity
- `DELETE` `/v1/admin/farmers/{user_id}/media/comments/{comment_id}` — Moderate Farmer Comment
- `GET` `/v1/admin/farmers/{user_id}/media/engagement` — Get Farmer Media Engagement
- `GET` `/v1/admin/farmers/{user_id}/orders` — Get Farmer Orders
- `GET` `/v1/admin/farmers/{user_id}/payments/bank-accounts` — Get Farmer Bank Accounts
- `POST` `/v1/admin/farmers/{user_id}/payments/bank-accounts/{account_id}/verify` — Verify Farmer Bank Account
- `GET` `/v1/admin/farmers/{user_id}/payments/ledger` — Get Farmer Payments Transactions
- `GET` `/v1/admin/farmers/{user_id}/payments/overview` — Get Farmer Payments Overview
- `POST` `/v1/admin/farmers/{user_id}/payments/reconcile` — Reconcile Farmer Payment
- `GET` `/v1/admin/farmers/{user_id}/payments/settlements` — Get Farmer Payments Settlements
- `GET` `/v1/admin/farmers/{user_id}/payments/transactions` — Get Farmer Payments Transactions
- `GET` `/v1/admin/farmers/{user_id}/pnl/entries` — Get Farmer Pnl Entries
- `PATCH` `/v1/admin/farmers/{user_id}/pnl/entries/{entry_id}` — Update Farmer Pnl Entry
- `GET` `/v1/admin/farmers/{user_id}/pnl/summary` — Get Farmer Pnl Summary
- `PATCH` `/v1/admin/farmers/{user_id}/profile` — Update Farmer Profile
- `GET` `/v1/admin/farmers/{user_id}/ratings` — Get Farmer Ratings List
- `GET` `/v1/admin/farmers/{user_id}/ratings/list` — Get Farmer Ratings List
- `GET` `/v1/admin/farmers/{user_id}/ratings/overview` — Get Farmer Ratings Overview
- `GET` `/v1/admin/farmers/{user_id}/ratings/prompts` — Get Farmer Rating Prompts
- `DELETE` `/v1/admin/farmers/{user_id}/ratings/{review_id}` — Delete Farmer Review
- `PATCH` `/v1/admin/farmers/{user_id}/ratings/{review_id}/moderate` — Moderate Farmer Review
- `GET` `/v1/admin/farmers/{user_id}/referrals` — Get Farmer Referrals Invitees
- `GET` `/v1/admin/farmers/{user_id}/referrals/invitees` — Get Farmer Referrals Invitees
- `GET` `/v1/admin/farmers/{user_id}/referrals/overview` — Get Farmer Referrals Overview
- `GET` `/v1/admin/farmers/{user_id}/referrals/rewards-ledger` — Get Farmer Referrals Rewards Ledger
- `POST` `/v1/admin/farmers/{user_id}/referrals/{referral_id}/action` — Action Farmer Referral
- `POST` `/v1/admin/farmers/{user_id}/referrals/{referral_id}/moderate` — Action Farmer Referral
- `GET` `/v1/admin/farmers/{user_id}/saved-following/connections` — Get Farmer Saved Connections
- `GET` `/v1/admin/farmers/{user_id}/saved-following/overview` — Get Farmer Saved Following Overview
- `GET` `/v1/admin/farmers/{user_id}/saved-following/searches-and-alerts` — Get Farmer Searches And Alerts
- `GET` `/v1/admin/farmers/{user_id}/saved-following/wishlist` — Get Farmer Saved Wishlist
- `DELETE` `/v1/admin/farmers/{user_id}/saved-following/{category}/{item_id}` — Delete Farmer Saved Item
- `GET` `/v1/admin/farmers/{user_id}/schemes` — Get Farmer Schemes
- `POST` `/v1/admin/farmers/{user_id}/schemes/{scheme_id}/assist` — Assist Farmer Scheme Application
- `POST` `/v1/admin/farmers/{user_id}/status` — Update Farmer Status
- `GET` `/v1/admin/farmers/{user_id}/summary` — Get Farmer Summary
- `GET` `/v1/admin/farmers/{user_id}/trees` — Get Farmer Trees
- `PUT` `/v1/admin/farmers/{user_id}/trees/{tree_id}/verify` — Verify Farmer Tree
- `GET` `/v1/admin/farmers/{user_id}/vault/documents` — Get Farmer Vault Documents
- `POST` `/v1/admin/farmers/{user_id}/vault/documents` — Upload Farmer Vault Document
- `GET` `/v1/admin/farmers/{user_id}/vault/documents/{doc_id}/activity` — Get Farmer Vault Document Activity
- `PUT` `/v1/admin/farmers/{user_id}/vault/documents/{doc_id}/status` — Verify Farmer Vault Document
- `PUT` `/v1/admin/farmers/{user_id}/vault/documents/{doc_id}/verify` — Verify Farmer Vault Document
- `GET` `/v1/admin/farmers/{user_id}/vault/overview` — Get Farmer Vault Overview

## Superadmin - Users (54)

- `GET` `/api/v1/admin/users` — List Users
- `POST` `/api/v1/admin/users` — Create User Admin
- `GET` `/api/v1/admin/users/` — List Users
- `POST` `/api/v1/admin/users/` — Create User Admin
- `GET` `/api/v1/admin/users/stats` — Get User Stats
- `GET` `/api/v1/admin/users/{user_id}/activities` — Get User Activities
- `GET` `/api/v1/admin/users/{user_id}/audit-trail` — Get User Audit Trail
- `GET` `/api/v1/admin/users/{user_id}/content/lots` — Get User Lots
- `GET` `/api/v1/admin/users/{user_id}/content/orders` — Get User Orders
- `GET` `/api/v1/admin/users/{user_id}/content/reviews` — Get User Reviews
- `GET` `/api/v1/admin/users/{user_id}/content/summary` — Get User Content Summary
- `GET` `/api/v1/admin/users/{user_id}/content/transport-trips` — Get User Transport Trips
- `GET` `/api/v1/admin/users/{user_id}/content/uploads` — Get User Uploads
- `DELETE` `/api/v1/admin/users/{user_id}/content/{entity_type}/{entity_id}` — Moderate Delete Content
- `GET` `/api/v1/admin/users/{user_id}/export` — Export User Dossier
- `POST` `/api/v1/admin/users/{user_id}/impersonate` — Impersonate User
- `GET` `/api/v1/admin/users/{user_id}/kyc` — Get User Kyc
- `PUT` `/api/v1/admin/users/{user_id}/kyc` — Override User Kyc
- `GET` `/api/v1/admin/users/{user_id}/logins` — Get User Logins
- `GET` `/api/v1/admin/users/{user_id}/personas` — Get User Personas
- `POST` `/api/v1/admin/users/{user_id}/personas/assign` — Assign User Personas
- `PATCH` `/api/v1/admin/users/{user_id}/profile` — Update User Profile Admin
- `GET` `/api/v1/admin/users/{user_id}/sessions` — Get User Sessions
- `POST` `/api/v1/admin/users/{user_id}/sessions/revoke` — Revoke User Sessions
- `POST` `/api/v1/admin/users/{user_id}/status` — Update Governance User Status
- `GET` `/api/v1/admin/users/{user_id}/summary` — Get User 360 Summary
- `POST` `/api/v1/admin/users/{user_id}/wallet/adjust` — Adjust User Wallet
- `GET` `/v1/admin/users` — List Users
- `POST` `/v1/admin/users` — Create User Admin
- `GET` `/v1/admin/users/` — List Users
- `POST` `/v1/admin/users/` — Create User Admin
- `GET` `/v1/admin/users/stats` — Get User Stats
- `GET` `/v1/admin/users/{user_id}/activities` — Get User Activities
- `GET` `/v1/admin/users/{user_id}/audit-trail` — Get User Audit Trail
- `GET` `/v1/admin/users/{user_id}/content/lots` — Get User Lots
- `GET` `/v1/admin/users/{user_id}/content/orders` — Get User Orders
- `GET` `/v1/admin/users/{user_id}/content/reviews` — Get User Reviews
- `GET` `/v1/admin/users/{user_id}/content/summary` — Get User Content Summary
- `GET` `/v1/admin/users/{user_id}/content/transport-trips` — Get User Transport Trips
- `GET` `/v1/admin/users/{user_id}/content/uploads` — Get User Uploads
- `DELETE` `/v1/admin/users/{user_id}/content/{entity_type}/{entity_id}` — Moderate Delete Content
- `GET` `/v1/admin/users/{user_id}/export` — Export User Dossier
- `POST` `/v1/admin/users/{user_id}/impersonate` — Impersonate User
- `GET` `/v1/admin/users/{user_id}/kyc` — Get User Kyc
- `PUT` `/v1/admin/users/{user_id}/kyc` — Override User Kyc
- `GET` `/v1/admin/users/{user_id}/logins` — Get User Logins
- `GET` `/v1/admin/users/{user_id}/personas` — Get User Personas
- `POST` `/v1/admin/users/{user_id}/personas/assign` — Assign User Personas
- `PATCH` `/v1/admin/users/{user_id}/profile` — Update User Profile Admin
- `GET` `/v1/admin/users/{user_id}/sessions` — Get User Sessions
- `POST` `/v1/admin/users/{user_id}/sessions/revoke` — Revoke User Sessions
- `POST` `/v1/admin/users/{user_id}/status` — Update Governance User Status
- `GET` `/v1/admin/users/{user_id}/summary` — Get User 360 Summary
- `POST` `/v1/admin/users/{user_id}/wallet/adjust` — Adjust User Wallet

## addresses (4)

- `GET` `/v1/addresses` — List Addresses
- `POST` `/v1/addresses` — Create Address
- `DELETE` `/v1/addresses/{address_id}` — Delete Address
- `PUT` `/v1/addresses/{address_id}` — Update Address

## admin (202)

- `GET` `/v1/admin/ads` — List Ad Campaigns
- `GET` `/v1/admin/ads/{ad_id}/analytics` — Ad Campaign Analytics
- `POST` `/v1/admin/ads/{ad_id}/approve` — Approve Ad Campaign
- `POST` `/v1/admin/ads/{ad_id}/reject` — Reject Ad Campaign
- `GET` `/v1/admin/advisory/articles` — List Advisory Articles
- `POST` `/v1/admin/advisory/articles` — Create Advisory Article
- `DELETE` `/v1/admin/advisory/articles/{article_id}` — Delete Advisory Article
- `GET` `/v1/admin/advisory/articles/{article_id}` — Get Advisory Article
- `PUT` `/v1/admin/advisory/articles/{article_id}` — Update Advisory Article
- `POST` `/v1/admin/advisory/articles/{article_id}/push` — Push Advisory Article
- `GET` `/v1/admin/advisory/scans` — Audit Advisory Scans
- `GET` `/v1/admin/ai/health` — Get Ai Health
- `GET` `/v1/admin/analytics/emarket` — Emarket Analytics
- `GET` `/v1/admin/analytics/summary` — Analytics Summary
- `GET` `/v1/admin/app-config` — Get Admin App Config
- `PUT` `/v1/admin/app-config` — Put Admin App Config
- `GET` `/v1/admin/approvals` — List Approvals
- `POST` `/v1/admin/approvals/{approval_id}/approve` — Approve Action
- `POST` `/v1/admin/approvals/{approval_id}/reject` — Reject Action
- `GET` `/v1/admin/audit` — Get Audit Log
- `GET` `/v1/admin/auth/security-policy` — Get Security Policy
- `PUT` `/v1/admin/auth/security-policy` — Update Security Policy
- `GET` `/v1/admin/auth/users` — List Auth Users
- `POST` `/v1/admin/auth/users/{uid}/reset-mpin` — Admin Reset Mpin
- `POST` `/v1/admin/auth/users/{uid}/revoke-sessions` — Admin Revoke Sessions
- `PUT` `/v1/admin/auth/users/{uid}/status` — Update Auth User Status
- `PUT` `/v1/admin/biofuel-trees/{tree_id}` — Update Biofuel Tree
- `POST` `/v1/admin/broadcast` — Send Broadcast
- `POST` `/v1/admin/broadcasts` — Create Broadcast
- `GET` `/v1/admin/chatbot/fallback-config` — Get Chatbot Fallback Config
- `PUT` `/v1/admin/chatbot/fallback-config` — Update Chatbot Fallback Config
- `GET` `/v1/admin/chatbot/handoffs` — List Chatbot Handoffs
- `POST` `/v1/admin/chatbot/handoffs/{ticket_id}/assign` — Assign Chatbot Handoff
- `GET` `/v1/admin/chatbot/intents` — Get Chatbot Intents
- `PUT` `/v1/admin/chatbot/intents` — Update Chatbot Intents
- `GET` `/v1/admin/chatbot/satisfaction` — Get Chatbot Satisfaction
- `GET` `/v1/admin/chatbot/transcripts` — List Chatbot Transcripts
- `GET` `/v1/admin/claims` — List Claims
- `POST` `/v1/admin/claims/{claim_id}/assign-surveyor` — Assign Claim Surveyor
- `PUT` `/v1/admin/claims/{userId}/{claimId}` — Advance Claim
- `GET` `/v1/admin/climate/carbon-audit` — Climate Carbon Audit
- `PUT` `/v1/admin/climate/varieties/{variety_id}` — Update Climate Variety
- `GET` `/v1/admin/cold-storage/bookings` — List Cold Storage Bookings
- `GET` `/v1/admin/cold-storage/facilities` — List Cold Storage Facilities
- `POST` `/v1/admin/cold-storage/facilities` — Onboard Cold Storage Facility
- `POST` `/v1/admin/cold-storage/facilities/{facility_id}/verify` — Verify Cold Storage Facility
- `GET` `/v1/admin/consents/{uid}` — Get Admin Consents
- `GET` `/v1/admin/content/{collection}` — List Content
- `POST` `/v1/admin/content/{collection}` — Create Content
- `DELETE` `/v1/admin/content/{collection}/{item_id}` — Delete Content
- `PUT` `/v1/admin/content/{collection}/{item_id}` — Update Content
- `GET` `/v1/admin/contracts` — List Contracts
- `POST` `/v1/admin/contracts` — Publish Contract
- `GET` `/v1/admin/contracts/{contract_id}/acceptances` — List Contract Acceptances
- `PUT` `/v1/admin/contracts/{contract_id}/status` — Update Contract Status
- `GET` `/v1/admin/courses/queue` — Course Review Queue
- `GET` `/v1/admin/courses/report` — Courses Report
- `POST` `/v1/admin/courses/{course_id}/feature` — Feature Course
- `POST` `/v1/admin/courses/{course_id}/review` — Review Course
- `GET` `/v1/admin/diary/summary` — Diary Regional Summary
- `GET` `/v1/admin/district-crops` — List District Crops
- `PUT` `/v1/admin/district-crops/{district}` — Upsert District Crops
- `POST` `/v1/admin/district-crops/{district}/approve` — Approve District Crops
- `GET` `/v1/admin/equipment/bookings` — List Equipment Bookings
- `DELETE` `/v1/admin/equipment/bookings/{booking_id}` — Admin Cancel Equipment Booking
- `GET` `/v1/admin/equipment/damage-claims` — Admin List Equipment Damage Claims
- `PUT` `/v1/admin/equipment/{equipment_id}/verify` — Verify Equipment
- `GET` `/v1/admin/escrow/holdings` — Escrow Holdings
- `GET` `/v1/admin/exceptions/pickup` — List Pickup Exceptions
- `GET` `/v1/admin/expert-handoffs` — List Expert Handoffs
- `POST` `/v1/admin/expert-handoffs/{ticket_id}/resolve` — Resolve Expert Handoff
- `GET` `/v1/admin/feature-flags` — Get Feature Flags
- `PUT` `/v1/admin/feature-flags` — Put Feature Flags
- `GET` `/v1/admin/finance/accounts` — List Finance Accounts
- `POST` `/v1/admin/finance/accounts/{account_id}/override-verify` — Override Verify Account
- `GET` `/v1/admin/finance/credit-scores` — Get Credit Score Distribution
- `GET` `/v1/admin/finance/loans` — List Finance Loans
- `PUT` `/v1/admin/finance/loans/{applicationId}/status` — Update Finance Loan Status
- `GET` `/v1/admin/flagged-rates` — List Flagged Rates
- `GET` `/v1/admin/fpo` — List Fpos
- `POST` `/v1/admin/fpo/pools` — Create Fpo Pool
- `PUT` `/v1/admin/fpo/pools/{pool_id}/status` — Update Fpo Pool Status
- `POST` `/v1/admin/fpo/verify/{fpo_id}` — Verify Fpo
- `GET` `/v1/admin/fpo/{fpo_id}/financials` — Get Fpo Financials
- `GET` `/v1/admin/fraud-queue` — List Fraud Queue
- `GET` `/v1/admin/gamification/ledger` — Gamification Ledger
- `POST` `/v1/admin/gamification/rewards` — Add Gamification Reward
- `POST` `/v1/admin/insurance/claim-payout-approvals/{approval_id}/approve` — Approve Claim Payout Signoff
- `PUT` `/v1/admin/insurance/rates` — Update Insurance Rates
- `GET` `/v1/admin/kyc/history` — List Kyc History
- `GET` `/v1/admin/kyc/pending` — List Pending Kyc
- `GET` `/v1/admin/kyc/queue` — Get Kyc Queue
- `POST` `/v1/admin/kyc/{doc_id}/reject` — Reject Kyc Document
- `POST` `/v1/admin/kyc/{doc_id}/request-more` — Request More Kyc Documents
- `POST` `/v1/admin/kyc/{doc_id}/review` — Review Kyc Document
- `POST` `/v1/admin/kyc/{doc_id}/verify` — Verify Kyc Document
- `GET` `/v1/admin/land-records/audit-log` — Land Records Audit Log
- `GET` `/v1/admin/land-records/audit-log/export` — Export Land Records Audit Log
- `GET` `/v1/admin/land-records/config` — Get Land Records Config
- `PUT` `/v1/admin/land-records/config` — Update Land Records Config
- `POST` `/v1/admin/land-records/seed` — Seed Land Records
- `GET` `/v1/admin/land-records/status` — Land Records Status
- `GET` `/v1/admin/land/leases/{lease_id}/agreement` — Inspect Lease Agreement
- `PUT` `/v1/admin/land/leases/{lease_id}/terminate` — Terminate Lease Arbitrated
- `GET` `/v1/admin/land/listings` — List Land Listings
- `GET` `/v1/admin/livestock/dairy/rate-charts` — Get Dairy Rate Charts Oversight
- `GET` `/v1/admin/livestock/gaushalas` — List Livestock Gaushalas
- `GET` `/v1/admin/livestock/orders` — Audit Livestock Orders
- `GET` `/v1/admin/livestock/vets` — List Livestock Vets
- `POST` `/v1/admin/livestock/vets/{vet_id}/verify` — Verify Livestock Vet
- `POST` `/v1/admin/locale-approvals` — Set Locale Approval
- `GET` `/v1/admin/locale-drafts` — List Locale Drafts
- `PUT` `/v1/admin/lots/{lot_id}/status` — Force Lot Status
- `POST` `/v1/admin/mandi/rates` — Create Manual Mandi Rate
- `POST` `/v1/admin/mandi/sync` — Trigger Mandi Sync
- `POST` `/v1/admin/market/lots/{lot_id}/moderate` — Moderate Lot
- `GET` `/v1/admin/marketplace/categories` — List Marketplace Categories
- `POST` `/v1/admin/marketplace/categories` — Create Marketplace Category
- `DELETE` `/v1/admin/marketplace/categories/{category_id}` — Delete Marketplace Category
- `PUT` `/v1/admin/marketplace/categories/{category_id}` — Update Marketplace Category
- `GET` `/v1/admin/marketplace/orders` — List Marketplace Orders
- `POST` `/v1/admin/marketplace/orders/{order_id}/refund` — Refund Marketplace Order
- `GET` `/v1/admin/marketplace/products` — List Marketplace Products
- `POST` `/v1/admin/marketplace/products` — Create Marketplace Product
- `PUT` `/v1/admin/marketplace/products/{product_id}` — Update Marketplace Product
- `GET` `/v1/admin/marketplace/products/{product_id}/certificates` — List Product Certificates
- `POST` `/v1/admin/marketplace/products/{product_id}/certificates` — Add Product Certificate
- `GET` `/v1/admin/master/{collection}` — Get Master Collection
- `POST` `/v1/admin/master/{collection}` — Upsert Master Entry
- `POST` `/v1/admin/master/{collection}/import` — Import Master Entries
- `DELETE` `/v1/admin/master/{collection}/{code}` — Soft Delete Master Entry
- `PUT` `/v1/admin/master/{collection}/{code}` — Update Master Entry
- `GET` `/v1/admin/moderation-queue` — List Moderation Queue
- `GET` `/v1/admin/moderation/queue` — Moderation Queue
- `POST` `/v1/admin/moderation/{item_id}/action` — Moderation Action
- `GET` `/v1/admin/notification-templates` — Get Notification Templates
- `PUT` `/v1/admin/notification-templates` — Update Notification Templates
- `POST` `/v1/admin/nurseries/{nursery_id}/verify` — Verify Tree Nursery
- `GET` `/v1/admin/overview` — Get Admin Overview
- `GET` `/v1/admin/partner-keys` — List Partner Keys
- `POST` `/v1/admin/partner-keys` — Issue Partner Key
- `POST` `/v1/admin/partner-keys/{key_id}/revoke` — Revoke Partner Key
- `GET` `/v1/admin/partner-keys/{key_id}/usage` — Partner Key Usage
- `GET` `/v1/admin/platform-config/ads-pricing` — Get Ads Pricing
- `PUT` `/v1/admin/platform-config/ads-pricing` — Update Ads Pricing
- `GET` `/v1/admin/platform-config/ai` — Get Platform Ai Config
- `PUT` `/v1/admin/platform-config/ai` — Put Platform Ai Config
- `GET` `/v1/admin/platform-config/carbon` — Get Carbon Config
- `PUT` `/v1/admin/platform-config/carbon` — Update Carbon Config
- `GET` `/v1/admin/platform-config/coins` — Get Coins Platform Config
- `PUT` `/v1/admin/platform-config/coins` — Update Coins Platform Config
- `GET` `/v1/admin/platform-config/grace-window` — Get Grace Window
- `PUT` `/v1/admin/platform-config/grace-window` — Update Grace Window
- `GET` `/v1/admin/platform-config/penalties` — Get Penalty Matrix Config
- `PUT` `/v1/admin/platform-config/penalties` — Update Penalty Matrix Config
- `POST` `/v1/admin/platform-config/penalties/waive` — Waive Penalty
- `GET` `/v1/admin/platform-config/referrals` — Get Referrals Config
- `PUT` `/v1/admin/platform-config/referrals` — Update Referrals Config
- `GET` `/v1/admin/pnl/benchmarks` — Get Pnl Benchmarks
- `PUT` `/v1/admin/pnl/benchmarks/{crop}` — Put Pnl Benchmark
- `GET` `/v1/admin/procurements` — List Procurements
- `GET` `/v1/admin/rates/flagged` — List Flagged Rates
- `GET` `/v1/admin/rates/pending` — List Pending Rates
- `POST` `/v1/admin/rates/{rate_id}/approve` — Approve Rate
- `POST` `/v1/admin/rates/{rate_id}/reject` — Reject Rate
- `DELETE` `/v1/admin/ratings/{rating_id}` — Remove Rating
- `GET` `/v1/admin/referrals/audit` — Referrals Audit
- `GET` `/v1/admin/reports` — List Reports
- `GET` `/v1/admin/reports/crops` — Crops Report
- `GET` `/v1/admin/reports/financial` — Get Admin Financial Report
- `GET` `/v1/admin/reports/transactions` — Transactions Report
- `POST` `/v1/admin/reports/{report_id}/resolve` — Resolve Report
- `GET` `/v1/admin/sellers` — List Sellers
- `POST` `/v1/admin/settlements/holds` — Create Settlement Hold
- `GET` `/v1/admin/soil-tests` — List Soil Tests
- `POST` `/v1/admin/soil-tests/{test_id}/results` — Upload Soil Test Result
- `GET` `/v1/admin/subscriptions` — List All Subscriptions
- `GET` `/v1/admin/transport/bookings` — List Transport Bookings
- `GET` `/v1/admin/transport/bookings/{booking_id}` — Get Transport Booking Detail
- `GET` `/v1/admin/transport/bookings/{booking_id}/route` — Get Transport Booking Route
- `PUT` `/v1/admin/transport/bookings/{booking_id}/status` — Intervene Transport Booking Status
- `GET` `/v1/admin/transport/drivers` — List All Transport Drivers
- `GET` `/v1/admin/transport/pricing-rules` — Get Transport Pricing Rules
- `PUT` `/v1/admin/transport/pricing-rules` — Update Transport Pricing Rules
- `GET` `/v1/admin/transport/vehicles` — List All Transport Vehicles
- `GET` `/v1/admin/tree/ngos` — List Tree Ngos
- `GET` `/v1/admin/tree/requests` — List Tree Requests
- `PUT` `/v1/admin/tree/requests/{request_id}/status` — Update Tree Request Status
- `GET` `/v1/admin/tree/requests/{request_id}/survival` — Get Sapling Survival
- `GET` `/v1/admin/users/export` — Export User Roster
- `POST` `/v1/admin/users/{target_uid}/status` — Update User Status
- `GET` `/v1/admin/users/{uid}` — Get User Details
- `GET` `/v1/admin/users/{uid}/farm-map` — Get User Farm Map
- `PUT` `/v1/admin/users/{uid}/personas` — Manage User Personas
- `GET` `/v1/admin/users/{uid}/role-profiles` — Get Role Profiles
- `PUT` `/v1/admin/users/{uid}/status` — Update User Status Sop
- `POST` `/v1/admin/verify-mpin` — Verify Admin Mpin
- `PUT` `/v1/admin/water/canal-schedule` — Put Canal Schedule
- `POST` `/v1/admin/water/groundwater-readings` — Ingest Groundwater Readings
- `PUT` `/v1/admin/water/subsidy-rules` — Put Subsidy Rules
- `GET` `/v1/admin/water/usage-stats` — Get Water Usage Stats
- `GET` `/v1/admin/workshops/{workshop_id}/roster` — Workshop Roster

## admin-console (74)

- `POST` `/v1/admin/advisory/pest-alerts` — Dispatch Pest Alert
- `GET` `/v1/admin/advisory/scans/accuracy` — Advisory Scan Accuracy
- `GET` `/v1/admin/advisory/soil-tests` — List Soil Tests
- `POST` `/v1/admin/advisory/soil-tests/{test_id}/validate` — Validate Soil Test
- `GET` `/v1/admin/biofuel-trees` — List Biofuel Trees
- `GET` `/v1/admin/buyers` — List Buyers
- `POST` `/v1/admin/buyers/{buyer_id}/suspend` — Suspend Buyer
- `POST` `/v1/admin/buyers/{buyer_id}/verify` — Verify Buyer
- `GET` `/v1/admin/chatbot/prompt-config` — Get Prompt Config
- `PUT` `/v1/admin/chatbot/prompt-config` — Put Prompt Config
- `GET` `/v1/admin/chatbot/sessions` — List Chatbot Sessions
- `GET` `/v1/admin/chatbot/sessions/{session_id}` — Get Chatbot Session
- `GET` `/v1/admin/climate/varieties` — List Climate Varieties
- `GET` `/v1/admin/cold-storages` — List Cold Storages
- `POST` `/v1/admin/cold-storages` — Create Cold Storage
- `PUT` `/v1/admin/cold-storages/{storage_id}` — Update Cold Storage
- `POST` `/v1/admin/content/channels/{channel_id}/moderate` — Moderate Channel
- `GET` `/v1/admin/content/news` — List News
- `POST` `/v1/admin/content/news` — Create News
- `DELETE` `/v1/admin/content/news/{news_id}` — Delete News
- `PUT` `/v1/admin/content/news/{news_id}` — Update News
- `GET` `/v1/admin/content/workshops` — List Workshops
- `PUT` `/v1/admin/content/workshops/{workshop_id}` — Update Workshop
- `GET` `/v1/admin/deals` — List Deals
- `POST` `/v1/admin/deals/{deal_id}/escalate` — Escalate Deal
- `GET` `/v1/admin/diary/entries` — List Diary Entries
- `GET` `/v1/admin/disputes` — List Disputes
- `GET` `/v1/admin/disputes/{dispute_id}` — Get Dispute
- `POST` `/v1/admin/disputes/{dispute_id}/resolve` — Resolve Dispute
- `POST` `/v1/admin/disputes/{dispute_id}/settlement` — Settle Dispute Ruling
- `GET` `/v1/admin/equipment` — List Equipment
- `POST` `/v1/admin/equipment/bookings/{booking_id}/escalate` — Escalate Equipment Booking
- `GET` `/v1/admin/experts` — List Experts
- `PUT` `/v1/admin/experts/{expert_id}` — Put Expert
- `GET` `/v1/admin/finance/bank-accounts` — List Bank Accounts
- `POST` `/v1/admin/finance/bank-accounts/{account_id}/override-verify` — Override Bank Account
- `GET` `/v1/admin/finance/kcc` — List Kcc Records
- `GET` `/v1/admin/fpos` — List Fpos
- `GET` `/v1/admin/fpos/{fpo_id}/pools` — Fpo Pools
- `POST` `/v1/admin/fpos/{fpo_id}/reject` — Reject Fpo
- `POST` `/v1/admin/fpos/{fpo_id}/verify` — Verify Fpo
- `POST` `/v1/admin/gamification/adjust` — Adjust Coins
- `GET` `/v1/admin/gamification/circulation` — Coin Circulation
- `GET` `/v1/admin/gamification/referral-fraud` — Referral Fraud
- `GET` `/v1/admin/gaushalas` — List Gaushalas
- `GET` `/v1/admin/insurance/claims` — List Insurance Claims
- `GET` `/v1/admin/insurance/rates` — List Insurance Rates
- `POST` `/v1/admin/insurance/rates` — Create Insurance Rate
- `GET` `/v1/admin/jobs/cron-logs` — List Cron Logs
- `POST` `/v1/admin/jobs/settlements/run` — Run Settlement Batch
- `GET` `/v1/admin/land-records/health` — Land Records Health
- `GET` `/v1/admin/land/leases` — List Land Leases
- `GET` `/v1/admin/lots` — List Lots
- `GET` `/v1/admin/mandi/rates` — List Mandi Rates
- `POST` `/v1/admin/mandi/rates/{rate_id}/approve` — Approve Mandi Rate
- `POST` `/v1/admin/mandi/rates/{rate_id}/reject` — Reject Mandi Rate
- `GET` `/v1/admin/ngos` — List Ngos
- `POST` `/v1/admin/ngos/{ngo_id}/verify` — Verify Ngo
- `GET` `/v1/admin/nurseries` — List Nurseries
- `GET` `/v1/admin/orders` — List Orders
- `POST` `/v1/admin/orders/{order_id}/refund` — Refund Order
- `GET` `/v1/admin/platform-config/commissions` — Get Commissions
- `PUT` `/v1/admin/platform-config/commissions` — Put Commissions
- `GET` `/v1/admin/sapling-requests` — List Sapling Requests
- `POST` `/v1/admin/sapling-requests/{request_id}/review` — Review Sapling Request
- `GET` `/v1/admin/settlements` — List Settlements
- `POST` `/v1/admin/settlements/{settlement_id}/mark-paid` — Mark Settlement Paid
- `POST` `/v1/admin/transport/transporters/{transporter_id}/suspend` — Suspend Transporter
- `POST` `/v1/admin/transport/vehicles/{vehicle_id}/verify` — Verify Vehicle
- `GET` `/v1/admin/vets` — List Vets
- `POST` `/v1/admin/vets/{vet_id}/reject` — Reject Vet
- `POST` `/v1/admin/vets/{vet_id}/verify` — Verify Vet
- `GET` `/v1/admin/water/schedules` — List Water Schedules
- `PUT` `/v1/admin/water/schedules/{schedule_id}` — Put Water Schedule

## admin-copilot (2)

- `GET` `/v1/admin/copilot/briefing` — Copilot Briefing
- `POST` `/v1/admin/copilot/query` — Copilot Query

## admin-nursery (3)

- `POST` `/v1/admin/nurseries/{nursery_id}/reject` — Reject Nursery Kyc
- `GET` `/v1/admin/nursery/kpis` — Get Admin Nursery Kpis
- `POST` `/v1/admin/plants/{plant_id}/moderate` — Moderate Plant

## admin-pickup-agents (3)

- `GET` `/v1/admin/pickup-agents` — Admin List Pickup Agents
- `POST` `/v1/admin/pickup-agents` — Admin Create Pickup Agent
- `PATCH` `/v1/admin/pickup-agents/{agent_id}` — Admin Update Pickup Agent

## ads (9)

- `POST` `/v1/ads` — Create Ad Campaign
- `GET` `/v1/ads/active` — List Active Ads
- `GET` `/v1/ads/mine` — List My Ad Campaigns
- `DELETE` `/v1/ads/{ad_id}` — Delete Ad Campaign
- `GET` `/v1/ads/{ad_id}` — Get Ad Campaign
- `PUT` `/v1/ads/{ad_id}` — Update Ad Campaign
- `GET` `/v1/ads/{ad_id}/analytics` — Get Ad Campaign Analytics
- `POST` `/v1/ads/{ad_id}/click` — Track Ad Click
- `POST` `/v1/ads/{ad_id}/impression` — Track Ad Impression

## advisory (10)

- `GET` `/v1/advisory/articles` — List Advisory Articles
- `POST` `/v1/advisory/crop-plan` — Crop Plan
- `POST` `/v1/advisory/crop-plan/confirm` — Crop Plan Confirm
- `POST` `/v1/advisory/disease-scan` — Disease Scan
- `GET` `/v1/advisory/disease-scans` — Disease Scans
- `DELETE` `/v1/advisory/disease-scans/{scan_id}` — Delete Disease Scan
- `POST` `/v1/advisory/npk` — Npk
- `GET` `/v1/advisory/pest-radar` — Pest Radar
- `POST` `/v1/advisory/saturation` — Saturation Check
- `POST` `/v1/advisory/sowing-intent` — Sowing Intent

## agent (5)

- `GET` `/v1/agent/rules` — List Rules
- `POST` `/v1/agent/rules` — Create Rule
- `POST` `/v1/agent/rules/parse` — Parse Rule
- `DELETE` `/v1/agent/rules/{rule_id}` — Delete Rule
- `POST` `/v1/agent/rules/{rule_id}/pause` — Pause Rule

## agri-market-seller (30)

- `GET` `/v1/agri-market-seller/coupons` — My Coupons
- `POST` `/v1/agri-market-seller/coupons` — Create Coupon
- `GET` `/v1/agri-market-seller/dashboard` — Seller Dashboard
- `GET` `/v1/agri-market-seller/earnings` — Seller Earnings
- `GET` `/v1/agri-market-seller/enquiries` — Enquiry Inbox
- `POST` `/v1/agri-market-seller/enquiries/{enquiry_id}/convert` — Convert Enquiry
- `POST` `/v1/agri-market-seller/enquiries/{enquiry_id}/respond` — Respond Enquiry
- `GET` `/v1/agri-market-seller/insights` — Seller Insights
- `GET` `/v1/agri-market-seller/offers` — My Offers
- `GET` `/v1/agri-market-seller/orders` — Orders Received
- `GET` `/v1/agri-market-seller/orders/{order_id}` — Order Detail
- `POST` `/v1/agri-market-seller/orders/{order_id}/action` — Order Action
- `GET` `/v1/agri-market-seller/orders/{order_id}/dispatch` — Get Dispatch
- `PUT` `/v1/agri-market-seller/orders/{order_id}/dispatch` — Put Dispatch
- `GET` `/v1/agri-market-seller/products` — My Products
- `POST` `/v1/agri-market-seller/products/{product_id}/enquiries` — Post Enquiry
- `PUT` `/v1/agri-market-seller/products/{product_id}/pricing` — Put Product Pricing
- `GET` `/v1/agri-market-seller/quotations` — My Quotations
- `POST` `/v1/agri-market-seller/quotations` — Create Quotation
- `GET` `/v1/agri-market-seller/quotations/{quotation_id}` — Get Quotation
- `POST` `/v1/agri-market-seller/quotations/{quotation_id}/respond` — Respond Quotation
- `GET` `/v1/agri-market-seller/reports/sales` — Sales Reports
- `GET` `/v1/agri-market-seller/reviews` — My Reviews
- `POST` `/v1/agri-market-seller/reviews/{rating_id}/respond` — Respond Review
- `GET` `/v1/agri-market-seller/shop` — Get Shop
- `PUT` `/v1/agri-market-seller/shop` — Put Shop
- `GET` `/v1/agri-market-seller/shops` — List Shops
- `GET` `/v1/agri-market-seller/stock` — Stock Overview
- `POST` `/v1/agri-market-seller/stock/entries` — Add Stock Entry
- `GET` `/v1/agri-market-seller/stock/movements` — Stock Movements

## ai-analysis (1)

- `GET` `/v1/ai-analysis` — Ai Analysis

## analytics (4)

- `GET` `/v1/analytics/customer` — Customer Analytics
- `POST` `/v1/analytics/events` — Ingest Events
- `GET` `/v1/analytics/north-star` — North Star
- `GET` `/v1/analytics/seller` — Seller Analytics

## app-config (3)

- `GET` `/v1/admin/app-config/veggie-box` — Get Veggie Box Config
- `PUT` `/v1/admin/app-config/veggie-box` — Update Veggie Box Config
- `GET` `/v1/app-config` — Get App Config

## auth (17)

- `POST` `/v1/auth/biometric` — Biometric Login
- `POST` `/v1/auth/biometric/register` — Biometric Register
- `POST` `/v1/auth/check` — Check Phone Status
- `POST` `/v1/auth/firebase-verify` — Firebase Verify
- `POST` `/v1/auth/login` — Login With Phone Mpin
- `POST` `/v1/auth/logout` — Logout
- `POST` `/v1/auth/mpin/reset` — Mpin Reset
- `POST` `/v1/auth/mpin/set` — Mpin Set
- `POST` `/v1/auth/mpin/verify` — Mpin Verify
- `POST` `/v1/auth/onboard` — Onboard User
- `POST` `/v1/auth/otp/send` — Otp Send
- `POST` `/v1/auth/otp/verify` — Otp Verify
- `POST` `/v1/auth/quick-login` — Quick Login
- `POST` `/v1/auth/refresh` — Refresh
- `POST` `/v1/auth/register` — Register
- `GET` `/v1/auth/sessions` — List Sessions
- `DELETE` `/v1/auth/sessions/{jti}` — Revoke Session

## auth-registration (2)

- `POST` `/v1/auth/registration/complete` — Complete Registration
- `POST` `/v1/auth/registration/profile` — Submit Registration Profile

## bank-accounts (5)

- `GET` `/v1/bank-accounts` — List Accounts
- `POST` `/v1/bank-accounts` — Create Account
- `DELETE` `/v1/bank-accounts/{account_id}` — Delete Account
- `POST` `/v1/bank-accounts/{account_id}/set-primary` — Set Primary
- `POST` `/v1/bank-accounts/{account_id}/verify` — Verify Account

## billing (5)

- `GET` `/v1/billing/invoices` — My Invoices
- `GET` `/v1/billing/plans` — Get Plans
- `POST` `/v1/billing/subscribe` — Subscribe
- `GET` `/v1/billing/subscription` — My Subscription
- `GET` `/v1/billing/subscriptions` — My Subscription History

## billing-admin (2)

- `GET` `/v1/admin/billing/config` — Get Billing Config
- `PUT` `/v1/admin/billing/config` — Put Billing Config

## broker (30)

- `GET` `/v1/broker/buyer-requirements` — List Buyer Requirements
- `POST` `/v1/broker/buyer-requirements` — Post Buyer Requirement
- `POST` `/v1/broker/buyer-requirements/{requirement_id}/respond` — Respond To Requirement
- `GET` `/v1/broker/commissions` — List Commissions
- `GET` `/v1/broker/dashboard` — Broker Dashboard
- `GET` `/v1/broker/deals` — List Deals
- `POST` `/v1/broker/deals` — Create Deal
- `DELETE` `/v1/broker/deals/{deal_id}` — Cancel Deal
- `GET` `/v1/broker/deals/{deal_id}` — Get Deal
- `PUT` `/v1/broker/deals/{deal_id}` — Update Deal
- `POST` `/v1/broker/deals/{deal_id}/chat-room` — Open Deal Chat Room
- `GET` `/v1/broker/deals/{deal_id}/contract` — Deal Contract Pdf
- `GET` `/v1/broker/deals/{deal_id}/disputes` — List Deal Disputes
- `POST` `/v1/broker/deals/{deal_id}/disputes` — Open Deal Dispute
- `POST` `/v1/broker/deals/{deal_id}/escalate` — Escalate Deadlocked Deal
- `POST` `/v1/broker/deals/{deal_id}/evidence` — Upload Deal Evidence
- `GET` `/v1/broker/deals/{deal_id}/messages` — Get Deal Messages
- `POST` `/v1/broker/deals/{deal_id}/messages` — Send Deal Message
- `GET` `/v1/broker/deals/{deal_id}/milestones` — List Deal Milestones
- `POST` `/v1/broker/deals/{deal_id}/milestones` — Add Deal Milestone
- `POST` `/v1/broker/deals/{deal_id}/payment-capture` — Capture Deal Payment
- `GET` `/v1/broker/deals/{deal_id}/receipt` — Deal Receipt Pdf
- `POST` `/v1/broker/deals/{deal_id}/release-payout` — Release Deal Payout
- `GET` `/v1/broker/deals/{deal_id}/vault` — View Deal Vault
- `PUT` `/v1/broker/deals/{deal_id}/vehicle` — Set Deal Vehicle
- `GET` `/v1/broker/leads` — List Leads
- `POST` `/v1/broker/leads` — Create Lead
- `DELETE` `/v1/broker/leads/{lead_id}` — Delete Lead
- `PUT` `/v1/broker/leads/{lead_id}` — Update Lead
- `GET` `/v1/broker/trust-tier` — Broker Trust Tier

## buyer_org (3)

- `GET` `/v1/buyer-org` — Get Buyer Org
- `POST` `/v1/buyer-org/invite` — Invite Member
- `DELETE` `/v1/buyer-org/members/{member_uid}` — Remove Member

## calls (6)

- `GET` `/v1/calls` — List Calls
- `POST` `/v1/calls` — Create Call
- `GET` `/v1/calls/{call_id}` — Get Call
- `POST` `/v1/calls/{call_id}/answer` — Answer Call
- `POST` `/v1/calls/{call_id}/decline` — Decline Call
- `POST` `/v1/calls/{call_id}/end` — End Call

## chat (6)

- `POST` `/v1/chat/direct` — Open Direct Chat
- `GET` `/v1/chat/rooms` — List Rooms
- `GET` `/v1/chat/rooms/{room_id}` — Get Room
- `GET` `/v1/chat/rooms/{room_id}/messages` — List Messages
- `POST` `/v1/chat/rooms/{room_id}/messages` — Post Message
- `POST` `/v1/chat/rooms/{room_id}/read` — Mark Read

## chatbot (8)

- `POST` `/v1/chatbot/expert-handoff` — Request Expert Handoff
- `GET` `/v1/chatbot/expert-tickets` — List Expert Tickets
- `GET` `/v1/chatbot/expert-tickets/{ticket_id}/messages` — Get Ticket Messages
- `POST` `/v1/chatbot/expert-tickets/{ticket_id}/messages` — Post Ticket Message
- `GET` `/v1/chatbot/experts` — List Available Experts
- `GET` `/v1/chatbot/handoffs` — List My Handoffs
- `GET` `/v1/chatbot/history` — Get Chat History
- `POST` `/v1/chatbot/messages` — Send Chatbot Message

## climate (4)

- `GET` `/v1/climate/carbon-potential` — Carbon Potential
- `POST` `/v1/climate/enrollments` — Create Enrollment
- `GET` `/v1/climate/enrollments/mine` — List My Enrollments
- `GET` `/v1/climate/resilient-varieties` — Resilient Varieties

## content (16)

- `GET` `/v1/channels` — List Channels
- `POST` `/v1/channels` — Create Channel
- `GET` `/v1/channels/schedule` — List Channel Schedules
- `POST` `/v1/channels/schedule/{bcast_id}/remind` — Toggle Broadcast Reminder
- `GET` `/v1/channels/{channel_id}/chat` — Get Chat
- `POST` `/v1/channels/{channel_id}/chat` — Post Chat
- `POST` `/v1/channels/{channel_id}/gift` — Send Gift
- `PUT` `/v1/channels/{channel_id}/pin` — Pin Announcement
- `GET` `/v1/channels/{channel_id}/polls` — List Polls
- `POST` `/v1/channels/{channel_id}/polls` — Create Poll
- `POST` `/v1/channels/{channel_id}/polls/{poll_id}/vote` — Vote Poll
- `GET` `/v1/channels/{channel_id}/questions` — List Questions
- `POST` `/v1/channels/{channel_id}/questions` — Ask Question
- `PUT` `/v1/channels/{channel_id}/questions/{q_id}/answer` — Answer Question
- `POST` `/v1/channels/{channel_id}/questions/{q_id}/upvote` — Upvote Question
- `GET` `/v1/news` — List News

## contracts (12)

- `GET` `/v1/contracts` — List Contracts
- `POST` `/v1/contracts` — Create Contract
- `GET` `/v1/contracts/analytics` — Contract Analytics
- `GET` `/v1/contracts/mine` — My Contracts
- `GET` `/v1/contracts/templates` — List Contract Templates
- `GET` `/v1/contracts/{contract_id}` — Get Contract
- `PUT` `/v1/contracts/{contract_id}` — Update Contract
- `POST` `/v1/contracts/{contract_id}/accept` — Accept Contract
- `POST` `/v1/contracts/{contract_id}/cancel` — Cancel Contract
- `POST` `/v1/contracts/{contract_id}/decline` — Decline Contract
- `GET` `/v1/contracts/{contract_id}/deliveries` — List Deliveries
- `POST` `/v1/contracts/{contract_id}/deliveries` — Create Delivery

## coupons (2)

- `GET` `/v1/coupons` — List Coupons
- `POST` `/v1/coupons/validate` — Validate Coupon

## courses (46)

- `POST` `/v1/assignments/{assignment_id}/submissions` — Submit Assignment
- `GET` `/v1/courses` — List Courses
- `POST` `/v1/courses` — Create Course
- `GET` `/v1/courses/mine` — My Courses
- `GET` `/v1/courses/my-learning` — My Learning
- `GET` `/v1/courses/my-questions` — My Questions
- `GET` `/v1/courses/purchased/list` — My Library
- `POST` `/v1/courses/purchases/verify` — Verify Purchase Removed
- `POST` `/v1/courses/purchases/{purchase_id}/cancel` — Cancel Purchase
- `GET` `/v1/courses/purchases/{purchase_id}/contract` — Get Purchase Contract
- `POST` `/v1/courses/purchases/{purchase_id}/disputes` — Dispute Purchase
- `GET` `/v1/courses/recommendations` — Course Recommendations
- `DELETE` `/v1/courses/{course_id}` — Delete Course
- `GET` `/v1/courses/{course_id}` — Get Course
- `PUT` `/v1/courses/{course_id}` — Update Course
- `POST` `/v1/courses/{course_id}/assignments` — Create Assignment
- `GET` `/v1/courses/{course_id}/certificate` — Get Course Certificate
- `POST` `/v1/courses/{course_id}/chat` — Open Course Instructor Chat
- `POST` `/v1/courses/{course_id}/contact-requests` — Create Contact Request
- `GET` `/v1/courses/{course_id}/contact-requests/mine` — My Contact Request
- `GET` `/v1/courses/{course_id}/curriculum` — Course Curriculum
- `POST` `/v1/courses/{course_id}/duplicate` — Duplicate Course
- `POST` `/v1/courses/{course_id}/enquiries` — Create Course Enquiry
- `POST` `/v1/courses/{course_id}/enroll` — Enroll Course
- `GET` `/v1/courses/{course_id}/learn` — Get Course Learning
- `POST` `/v1/courses/{course_id}/lessons/{lesson_id}/progress` — Update Lesson Progress
- `POST` `/v1/courses/{course_id}/modules` — Add Module
- `DELETE` `/v1/courses/{course_id}/modules/{module_id}` — Delete Module
- `PUT` `/v1/courses/{course_id}/modules/{module_id}` — Update Module
- `GET` `/v1/courses/{course_id}/progress` — Course Progress
- `POST` `/v1/courses/{course_id}/purchase` — Purchase Course Removed
- `GET` `/v1/courses/{course_id}/questions` — List Course Questions
- `POST` `/v1/courses/{course_id}/questions` — Ask Course Question
- `POST` `/v1/courses/{course_id}/questions/{question_id}/answers` — Answer Course Question
- `GET` `/v1/courses/{course_id}/reviews` — List Course Reviews
- `POST` `/v1/courses/{course_id}/reviews` — Submit Review
- `DELETE` `/v1/courses/{course_id}/save` — Unsave Course
- `POST` `/v1/courses/{course_id}/save` — Save Course
- `GET` `/v1/instructor/courses/{course_id}/learners` — Instructor Course Learners
- `POST` `/v1/instructor/courses/{course_id}/learners/{student_id}/regrant` — Regrant Course Access
- `POST` `/v1/instructor/courses/{course_id}/learners/{student_id}/revoke` — Revoke Course Access
- `GET` `/v1/instructor/enrollment-requests` — Instructor Enrollment Requests
- `POST` `/v1/instructor/enrollment-requests/{request_id}/dismiss` — Dismiss Contact Request
- `POST` `/v1/instructor/enrollment-requests/{request_id}/grant` — Grant Course Access
- `GET` `/v1/instructor/settlements` — Instructor Settlements
- `POST` `/v1/sessions/{session_id}/check-in` — Check In Session

## dairy (20)

- `GET` `/v1/dairy/bids/browse` — Browse Farmer Bids
- `GET` `/v1/dairy/collections/{collection_id}/otp` — Reveal Collection Otp
- `GET` `/v1/dairy/commission-statements` — Commission Statements
- `GET` `/v1/dairy/commission-structure` — Dairy Commission Structure
- `GET` `/v1/dairy/dairies/{manager_id}` — Dairy Card
- `GET` `/v1/dairy/dashboard` — Dairy Dashboard
- `GET` `/v1/dairy/demands/browse` — Browse Dairy Demands
- `GET` `/v1/dairy/farmer/home` — Farmer Dairy Home
- `GET` `/v1/dairy/farmer/ratings` — Farmer Dairy Ratings
- `GET` `/v1/dairy/farmers/{farmer_id}` — Farmer Card
- `GET` `/v1/dairy/farmers/{farmer_id}/reliability` — Farmer Reliability
- `GET` `/v1/dairy/purchases/{purchase_id}/chat-room` — Dairy Purchase Chat Room
- `POST` `/v1/dairy/purchases/{purchase_id}/contract/esign` — Esign Purchase Contract
- `GET` `/v1/dairy/purchases/{purchase_id}/receipt` — Dairy Purchase Receipt
- `GET` `/v1/dairy/ratings` — Dairy Ratings
- `GET` `/v1/dairy/standing-orders` — List Dairy Standing Orders
- `POST` `/v1/dairy/standing-orders` — Create Dairy Standing Order
- `PUT` `/v1/dairy/standing-orders/{order_id}` — Update Dairy Standing Order
- `POST` `/v1/dairy/standing-orders/{order_id}/close` — Close Dairy Standing Order
- `GET` `/v1/dairy/standing/browse` — Browse Dairy Standing Orders

## dairy-manager (22)

- `GET` `/v1/dairy-manager/analytics` — Get Dairy Manager Analytics
- `GET` `/v1/dairy-manager/bids` — List Dairy Bids
- `POST` `/v1/dairy-manager/bids` — Submit Dairy Bid
- `POST` `/v1/dairy-manager/bids/{bid_id}/accept` — Accept Dairy Bid
- `POST` `/v1/dairy-manager/bids/{bid_id}/counter` — Counter Dairy Bid
- `GET` `/v1/dairy-manager/collection-check` — List Collection Checks
- `POST` `/v1/dairy-manager/collection-check` — Record Collection Check
- `POST` `/v1/dairy-manager/collections/otp/send` — Send Collection Otp
- `POST` `/v1/dairy-manager/collections/otp/verify` — Verify Collection Otp
- `POST` `/v1/dairy-manager/collections/qr` — Issue Collection Qr
- `POST` `/v1/dairy-manager/collections/qr/scan` — Scan Collection Qr
- `POST` `/v1/dairy-manager/collections/{collection_id}/flag-review` — Review Collection Flag
- `GET` `/v1/dairy-manager/demands` — List Dairy Demands
- `POST` `/v1/dairy-manager/demands` — Create Dairy Demand
- `GET` `/v1/dairy-manager/milk-slips` — List Milk Slips
- `GET` `/v1/dairy-manager/pickup-slots` — List Pickup Slots
- `POST` `/v1/dairy-manager/pickup-slots/{slot_id}/book` — Book Pickup Slot
- `GET` `/v1/dairy-manager/rate-chart` — Get Dairy Rate Chart
- `PUT` `/v1/dairy-manager/rate-chart` — Update Dairy Rate Chart
- `GET` `/v1/dairy-manager/routes` — List Procurement Routes
- `POST` `/v1/dairy-manager/routes` — Create Procurement Route
- `POST` `/v1/dairy-manager/routes/{route_id}/status` — Update Route Status

## dashboard (1)

- `GET` `/v1/dashboard/home` — Home Dashboard

## demands (14)

- `GET` `/v1/demands` — List Demands
- `POST` `/v1/demands` — Create Demand
- `GET` `/v1/demands/browse` — Browse Demands
- `GET` `/v1/demands/matches` — Match Demands
- `GET` `/v1/demands/standing` — Browse Standing Orders
- `DELETE` `/v1/demands/{demand_id}` — Delete Demand
- `GET` `/v1/demands/{demand_id}` — Get Demand
- `PUT` `/v1/demands/{demand_id}` — Update Demand
- `POST` `/v1/demands/{demand_id}/close` — Close Demand
- `POST` `/v1/demands/{demand_id}/duplicate` — Duplicate Demand
- `POST` `/v1/demands/{demand_id}/fulfil` — Fulfil Demand
- `POST` `/v1/demands/{demand_id}/pause` — Pause Demand
- `POST` `/v1/demands/{demand_id}/reopen` — Reopen Demand
- `POST` `/v1/demands/{demand_id}/resume` — Resume Demand

## devices (2)

- `POST` `/v1/devices` — Register Device
- `DELETE` `/v1/devices/{token_hash}` — Delete Device

## diary (9)

- `GET` `/v1/diary/analytics/summary` — Analytics Summary
- `GET` `/v1/diary/entries` — List Entries
- `POST` `/v1/diary/entries` — Create Entry
- `DELETE` `/v1/diary/entries/{entry_id}` — Delete Entry
- `PUT` `/v1/diary/entries/{entry_id}` — Update Entry
- `POST` `/v1/diary/entries/{entry_id}/photos` — Upload Entry Photos
- `POST` `/v1/diary/receipt-scan` — Scan Receipt
- `GET` `/v1/diary/report` — Diary Report
- `GET` `/v1/diary/report.csv` — Diary Report Csv

## direct-buyer (21)

- `GET` `/v1/direct-buyer/analytics` — Buyer Analytics
- `GET` `/v1/direct-buyer/buyers/{buyer_id}` — Buyer Card
- `GET` `/v1/direct-buyer/commission-structure` — Commission Structure
- `GET` `/v1/direct-buyer/dashboard` — Buyer Home
- `GET` `/v1/direct-buyer/farmer-posts` — Farmer Posts Live
- `GET` `/v1/direct-buyer/farmer/home` — Farmer Home
- `GET` `/v1/direct-buyer/farmer/ratings` — Farmer Self Ratings
- `GET` `/v1/direct-buyer/farmers/{farmer_id}` — Farmer Card
- `GET` `/v1/direct-buyer/farmers/{farmer_id}/reliability` — Get Farmer Reliability
- `GET` `/v1/direct-buyer/feed` — Buyer Feed
- `GET` `/v1/direct-buyer/profile` — Buyer Profile
- `GET` `/v1/direct-buyer/ratings` — Buyer Self Ratings
- `GET` `/v1/direct-buyer/saved-farmers` — List Saved Farmers
- `POST` `/v1/direct-buyer/saved-farmers` — Save Farmer
- `DELETE` `/v1/direct-buyer/saved-farmers/{farmer_id}` — Unsave Farmer
- `GET` `/v1/direct-buyer/standing-orders` — List Standing Orders
- `POST` `/v1/direct-buyer/standing-orders` — Create Standing Order
- `PUT` `/v1/direct-buyer/standing-orders/{order_id}` — Update Standing Order
- `POST` `/v1/direct-buyer/standing-orders/{order_id}/close` — Close Standing Order
- `GET` `/v1/direct-buyer/statements` — Get Buyer Statements
- `GET` `/v1/direct-buyer/verification` — Buyer Verification

## equipment (9)

- `GET` `/v1/equipment` — List Equipment
- `DELETE` `/v1/equipment/bookings/{booking_id}` — Cancel Booking
- `POST` `/v1/equipment/bookings/{booking_id}/cancel` — Cancel Booking With Reason
- `GET` `/v1/equipment/my-bookings` — My Bookings
- `POST` `/v1/equipment/reports` — Report Issue
- `POST` `/v1/equipment/slots/{slot_id}/book` — Book Slot
- `POST` `/v1/equipment/slots/{slot_id}/waitlist` — Join Waitlist
- `POST` `/v1/equipment/{equipment_id}/quote` — Quote Equipment
- `GET` `/v1/equipment/{equipment_id}/slots` — Get Slots

## equipment-owner (22)

- `POST` `/v1/equipment` — Create Equipment
- `GET` `/v1/equipment/bookings/pending` — Pending Bookings
- `POST` `/v1/equipment/bookings/{booking_id}/approve` — Approve Booking
- `GET` `/v1/equipment/bookings/{booking_id}/check-in` — List Check In Pins
- `POST` `/v1/equipment/bookings/{booking_id}/check-in` — Check In Pin
- `POST` `/v1/equipment/bookings/{booking_id}/counter` — Counter Booking Quote
- `GET` `/v1/equipment/bookings/{booking_id}/execution` — Get Booking Execution
- `POST` `/v1/equipment/bookings/{booking_id}/execution` — Update Booking Execution
- `POST` `/v1/equipment/bookings/{booking_id}/reject` — Reject Booking
- `GET` `/v1/equipment/owner/analytics` — Get Equipment Owner Analytics
- `GET` `/v1/equipment/owner/damage-claims` — List Damage Claims
- `POST` `/v1/equipment/owner/damage-claims` — Create Damage Claim
- `POST` `/v1/equipment/owner/damage-claims/{claim_id}/confirm-estimate` — Confirm Claim Estimate
- `POST` `/v1/equipment/owner/damage-claims/{claim_id}/resolve` — Resolve Damage Claim
- `GET` `/v1/equipment/owner/dashboard` — Owner Dashboard
- `GET` `/v1/equipment/owner/fleet` — Owner Fleet
- `GET` `/v1/equipment/owner/maintenance` — Maintenance Overview
- `GET` `/v1/equipment/owner/requests` — Owner Requests
- `GET` `/v1/equipment/owner/tds-statements` — Owner Tds Statements
- `PUT` `/v1/equipment/{equipment_id}` — Update Equipment
- `POST` `/v1/equipment/{equipment_id}/maintenance` — Append Maintenance Log
- `PUT` `/v1/equipment/{equipment_id}/pricing-rules` — Update Pricing Rules

## equipment-rental (17)

- `GET` `/v1/equipment-rental/badge` — Verified Badge
- `GET` `/v1/equipment-rental/blacklist` — List Blacklist
- `POST` `/v1/equipment-rental/blacklist` — Blacklist User
- `DELETE` `/v1/equipment-rental/blacklist/{user_id}` — Unblacklist User
- `GET` `/v1/equipment-rental/commission` — Commission View
- `GET` `/v1/equipment-rental/demand-heatmap` — Demand Heatmap
- `GET` `/v1/equipment-rental/monitoring/bookings` — Monitoring Bookings
- `GET` `/v1/equipment-rental/policies` — Platform Policies
- `GET` `/v1/equipment-rental/ranking/explain` — Ranking Explain
- `GET` `/v1/equipment-rental/recommendations` — Owner Recommendations
- `GET` `/v1/equipment-rental/reminders` — Equipment Reminders
- `GET` `/v1/equipment-rental/reports` — My Reports
- `POST` `/v1/equipment-rental/reports` — Report User
- `GET` `/v1/equipment-rental/risk/farmers` — Farmer Risk Signals
- `GET` `/v1/equipment-rental/settlements` — Settlement Tracking
- `POST` `/v1/equipment-rental/verification/documents` — Submit Verification Document
- `GET` `/v1/equipment-rental/verification/status` — Verification Status

## equipment-rental-shared (23)

- `GET` `/v1/equipment/bookings/{booking_id}/chat-room` — Get Booking Chat Room
- `GET` `/v1/equipment/bookings/{booking_id}/contract` — Get Contract
- `POST` `/v1/equipment/bookings/{booking_id}/contract` — Generate Contract
- `POST` `/v1/equipment/bookings/{booking_id}/contract/esign` — Esign Contract
- `GET` `/v1/equipment/bookings/{booking_id}/contract/pdf` — Contract Pdf
- `POST` `/v1/equipment/bookings/{booking_id}/counter/accept` — Accept Counter Offer
- `POST` `/v1/equipment/bookings/{booking_id}/counter/decline` — Decline Counter Offer
- `POST` `/v1/equipment/bookings/{booking_id}/deposit` — Collect Security Deposit
- `POST` `/v1/equipment/bookings/{booking_id}/deposit/forfeit` — Forfeit Security Deposit
- `POST` `/v1/equipment/bookings/{booking_id}/disputes` — Open Dispute
- `GET` `/v1/equipment/bookings/{booking_id}/invoice` — Booking Invoice
- `POST` `/v1/equipment/bookings/{booking_id}/payments` — Record Booking Payment
- `POST` `/v1/equipment/bookings/{booking_id}/payments/order` — Create Booking Payment Order
- `POST` `/v1/equipment/bookings/{booking_id}/payments/verify` — Verify Booking Payment
- `POST` `/v1/equipment/bookings/{booking_id}/refund` — Refund Booking Payment
- `GET` `/v1/equipment/demand-posts` — Browse Demand Posts
- `POST` `/v1/equipment/demand-posts` — Create Demand Post
- `GET` `/v1/equipment/demand-posts/mine` — My Demand Posts
- `DELETE` `/v1/equipment/demand-posts/{post_id}` — Delete Demand Post
- `POST` `/v1/equipment/demand-posts/{post_id}/quotes` — Quote Demand Post
- `GET` `/v1/equipment/disputes` — My Disputes
- `GET` `/v1/equipment/disputes/{dispute_id}` — Get Dispute
- `POST` `/v1/equipment/disputes/{dispute_id}/evidence` — Add Dispute Evidence

## exporter (50)

- `GET` `/v1/exporter/analytics` — Exporter Analytics
- `GET` `/v1/exporter/applications/mine` — My Applications
- `GET` `/v1/exporter/applications/{application_id}` — Get Application
- `POST` `/v1/exporter/applications/{application_id}/contact` — Unlock Application Contact
- `POST` `/v1/exporter/applications/{application_id}/dismiss` — Dismiss Application
- `POST` `/v1/exporter/applications/{application_id}/outcome` — Report Outcome
- `POST` `/v1/exporter/applications/{application_id}/report` — Report Application Issue
- `POST` `/v1/exporter/applications/{application_id}/withdraw` — Withdraw Application
- `GET` `/v1/exporter/connections` — My Connections
- `GET` `/v1/exporter/connections/mine` — My Connections Farmer
- `GET` `/v1/exporter/dashboard` — Exporter Dashboard
- `GET` `/v1/exporter/opportunities` — Browse Opportunities
- `GET` `/v1/exporter/opportunities/{rfq_id}` — Get Opportunity
- `GET` `/v1/exporter/orders` — List Orders
- `GET` `/v1/exporter/orders/{order_id}` — Get Order
- `GET` `/v1/exporter/orders/{order_id}/documents` — List Order Documents
- `POST` `/v1/exporter/orders/{order_id}/documents` — Add Order Document
- `DELETE` `/v1/exporter/orders/{order_id}/documents/{doc_id}` — Delete Order Document
- `GET` `/v1/exporter/orders/{order_id}/finance` — Order Finance
- `POST` `/v1/exporter/orders/{order_id}/lc` — Set Order Lc
- `POST` `/v1/exporter/orders/{order_id}/remittances` — Add Remittance
- `PUT` `/v1/exporter/orders/{order_id}/shipment` — Set Shipment
- `POST` `/v1/exporter/orders/{order_id}/shipment/events` — Add Shipment Event
- `POST` `/v1/exporter/orders/{order_id}/status` — Set Order Status
- `GET` `/v1/exporter/profile` — Exporter Profile
- `GET` `/v1/exporter/quotes/mine` — My Quotes
- `POST` `/v1/exporter/quotes/{quote_id}/accept` — Accept Quote
- `POST` `/v1/exporter/quotes/{quote_id}/reject` — Reject Quote
- `GET` `/v1/exporter/readiness/mine` — Get Export Readiness
- `PUT` `/v1/exporter/readiness/mine` — Put Export Readiness
- `GET` `/v1/exporter/rfqs` — List Rfqs
- `POST` `/v1/exporter/rfqs` — Create Rfq
- `GET` `/v1/exporter/rfqs/browse` — Browse Rfqs
- `DELETE` `/v1/exporter/rfqs/{rfq_id}` — Delete Rfq
- `GET` `/v1/exporter/rfqs/{rfq_id}` — Get Rfq
- `PUT` `/v1/exporter/rfqs/{rfq_id}` — Update Rfq
- `GET` `/v1/exporter/rfqs/{rfq_id}/applications` — List Rfq Applications
- `POST` `/v1/exporter/rfqs/{rfq_id}/applications` — Create Application
- `POST` `/v1/exporter/rfqs/{rfq_id}/close` — Close Rfq
- `POST` `/v1/exporter/rfqs/{rfq_id}/fulfill` — Fulfill Rfq
- `POST` `/v1/exporter/rfqs/{rfq_id}/pause` — Pause Rfq
- `POST` `/v1/exporter/rfqs/{rfq_id}/publish` — Publish Rfq
- `GET` `/v1/exporter/rfqs/{rfq_id}/quotes` — List Rfq Quotes
- `POST` `/v1/exporter/rfqs/{rfq_id}/quotes` — Create Quote
- `POST` `/v1/exporter/rfqs/{rfq_id}/reopen` — Reopen Rfq
- `POST` `/v1/exporter/rfqs/{rfq_id}/resume` — Resume Rfq
- `GET` `/v1/exporter/suppliers` — List Suppliers
- `GET` `/v1/exporter/suppliers/saved` — List Saved Suppliers
- `POST` `/v1/exporter/suppliers/{seller_id}/save` — Save Supplier
- `DELETE` `/v1/exporter/suppliers/{seller_id}/saved` — Unsave Supplier

## faq (4)

- `GET` `/v1/faq` — List Faq
- `POST` `/v1/faq` — Create Faq
- `DELETE` `/v1/faq/{article_id}` — Delete Faq
- `PUT` `/v1/faq/{article_id}` — Update Faq

## farmer (13)

- `GET` `/v1/farmer/crops` — List Crop Cycles
- `PATCH` `/v1/farmer/crops/{cycle_id}` — Patch Crop Cycle
- `GET` `/v1/farmer/deals` — List Deals
- `GET` `/v1/farmer/deals/{deal_id}` — Get Deal
- `POST` `/v1/farmer/deals/{deal_id}/accept` — Accept Deal
- `GET` `/v1/farmer/deals/{deal_id}/disputes` — List Farmer Deal Disputes
- `POST` `/v1/farmer/deals/{deal_id}/disputes` — Open Farmer Deal Dispute
- `POST` `/v1/farmer/deals/{deal_id}/evidence` — Upload Deal Evidence
- `GET` `/v1/farmer/deals/{deal_id}/messages` — Get Deal Messages
- `POST` `/v1/farmer/deals/{deal_id}/messages` — Send Deal Message
- `GET` `/v1/farmer/deals/{deal_id}/milestones` — List Deal Milestones
- `POST` `/v1/farmer/deals/{deal_id}/respond` — Respond To Deal
- `GET` `/v1/farmer/deals/{deal_id}/vault` — View Deal Vault

## finance (5)

- `GET` `/v1/finance/credit-score` — Credit Score
- `GET` `/v1/finance/kcc` — Kcc
- `POST` `/v1/finance/loan-calculator` — Loan Calculator
- `GET` `/v1/finance/loans` — List Loans
- `POST` `/v1/finance/loans/apply` — Apply Loan

## follows (9)

- `GET` `/v1/mandi/favorites` — List Mandi Favorites
- `POST` `/v1/mandi/favorites` — Add Mandi Favorite
- `DELETE` `/v1/mandi/favorites/{mandi_id}` — Remove Mandi Favorite
- `GET` `/v1/mandi/watchlist` — List Watchlist
- `POST` `/v1/mandi/watchlist` — Add Watchlist
- `DELETE` `/v1/mandi/watchlist/{slug}` — Remove Watchlist
- `GET` `/v1/users/me/follows` — My Follows
- `DELETE` `/v1/users/{user_id}/follow` — Unfollow User
- `POST` `/v1/users/{user_id}/follow` — Follow User

## fpo (7)

- `GET` `/v1/fpo/directory` — Fpo Directory
- `GET` `/v1/fpo/machinery` — Machinery Calendar
- `GET` `/v1/fpo/me` — Fpo Me
- `GET` `/v1/fpo/pools` — List Pools
- `POST` `/v1/fpo/pools/{pool_id}/join` — Join Pool
- `POST` `/v1/fpo/{fpo_id}/join-request` — Request Join Fpo
- `POST` `/v1/fpo/{fpo_id}/join-request/approve` — Approve Join Fpo

## gamification (5)

- `GET` `/v1/gamification/leaderboard` — Get Coin Leaderboard
- `GET` `/v1/gamification/ledger` — Get Coin Ledger
- `POST` `/v1/gamification/redeem` — Redeem Coins
- `GET` `/v1/gamification/rewards` — Get Rewards Catalog
- `GET` `/v1/gamification/status` — Get Gamification Status

## geo (4)

- `POST` `/v1/geo/geocode` — Geocode
- `GET` `/v1/geo/places/autocomplete` — Autocomplete
- `GET` `/v1/geo/places/{place_id}` — Place Details
- `POST` `/v1/geo/route` — Route

## gyan (10)

- `GET` `/v1/blogs` — List Blogs
- `POST` `/v1/blogs/{blog_id}/bookmark` — Toggle Bookmark
- `POST` `/v1/blogs/{blog_id}/like` — Like Blog
- `GET` `/v1/expert-talks` — List Expert Talks
- `POST` `/v1/expert-talks/{talk_id}/questions` — Ask Question
- `POST` `/v1/expert-talks/{talk_id}/register` — Register Talk
- `GET` `/v1/videos` — List Videos
- `GET` `/v1/workshops` — List Workshops
- `POST` `/v1/workshops/{workshop_id}/enroll` — Enroll Workshop
- `POST` `/v1/workshops/{workshop_id}/enroll/verify` — Verify Workshop Enroll

## insurance (27)

- `GET` `/v1/insurance/claims` — List Claims
- `POST` `/v1/insurance/claims` — Submit Claim
- `POST` `/v1/insurance/claims/from-uploads` — Submit Claim From Uploads
- `GET` `/v1/insurance/claims/{claim_id}` — Get Claim
- `POST` `/v1/insurance/claims/{claim_id}/appeal` — Appeal Claim
- `GET` `/v1/insurance/policies` — List Policies
- `POST` `/v1/insurance/policies/apply` — Apply Policy
- `GET` `/v1/insurance/policies/{policy_id}/certificate` — Policy Certificate
- `POST` `/v1/insurance/premium-calculator` — Premium Calculator
- `GET` `/v1/insurance/provider/claims` — Provider List Claims
- `GET` `/v1/insurance/provider/claims/{claim_id}` — Provider Get Claim
- `POST` `/v1/insurance/provider/claims/{claim_id}/disburse` — Provider Disburse Claim
- `POST` `/v1/insurance/provider/claims/{claim_id}/payout-approval-request` — Provider Request Payout Approval
- `POST` `/v1/insurance/provider/claims/{claim_id}/review` — Provider Review Claim
- `POST` `/v1/insurance/provider/claims/{claim_id}/schedule_survey` — Provider Schedule Survey
- `POST` `/v1/insurance/provider/claims/{claim_id}/survey_report` — Provider Submit Survey Report
- `GET` `/v1/insurance/provider/policies` — Provider List Policies
- `GET` `/v1/insurance/provider/policies/{policy_id}` — Provider Get Policy
- `POST` `/v1/insurance/provider/policies/{policy_id}/review` — Provider Review Policy
- `POST` `/v1/insurance/provider/rates` — Provider Create Rate
- `GET` `/v1/insurance/provider/stats` — Provider Stats
- `GET` `/v1/insurance/provider/stats/export` — Provider Stats Export
- `GET` `/v1/insurance/provider/surveyors` — Provider List Surveyors
- `POST` `/v1/insurance/provider/surveyors` — Provider Add Surveyor
- `DELETE` `/v1/insurance/provider/surveyors/{surveyor_id}` — Provider Remove Surveyor
- `GET` `/v1/insurance/rates` — List Rates
- `GET` `/v1/insurance/schemes` — List Schemes

## intelligence (1)

- `GET` `/v1/intelligence` — Intelligence

## jobs (23)

- `POST` `/v1/jobs/admin-briefing/run` — Run Admin Briefing Job
- `POST` `/v1/jobs/ai-calibration/backfill` — Backfill Ai Calibration Job
- `POST` `/v1/jobs/ai-calibration/run` — Run Ai Calibration Job
- `POST` `/v1/jobs/ai-decisions/export` — Export Ai Decisions Job
- `POST` `/v1/jobs/ai-golden/run` — Run Ai Golden Job
- `POST` `/v1/jobs/broker/offers/expire` — Expire Stale Broker Offers
- `POST` `/v1/jobs/churn/score` — Run Churn Scoring Job
- `POST` `/v1/jobs/dairy/adulteration/route-summary` — Dairy Adulteration Route Summary Job
- `POST` `/v1/jobs/demands/standing/run` — Run Standing Demands Job
- `POST` `/v1/jobs/district-crops/propose` — Propose District Crops Job
- `POST` `/v1/jobs/escrow/release-due` — Release Due Escrow Job
- `POST` `/v1/jobs/fraud_scan` — Run Fraud Scan Job
- `POST` `/v1/jobs/gateway-health/run` — Run Gateway Health Job
- `POST` `/v1/jobs/kyc/expiry-reminders` — Kyc Expiry Reminders Job
- `POST` `/v1/jobs/kyc/reverify-expired-instructor-licences` — Reverify Expired Instructor Licences Job
- `POST` `/v1/jobs/notifications_digest/run` — Run Notifications Digest Job
- `POST` `/v1/jobs/payments/reconcile` — Reconcile Payments Job
- `POST` `/v1/jobs/pickup/reminders` — Run Pickup Reminders Job
- `POST` `/v1/jobs/rent-reminders/run` — Run Rent Reminders Job
- `POST` `/v1/jobs/saved-search-alerts` — Run Saved Search Alerts Job
- `POST` `/v1/jobs/search_reindex` — Run Search Reindex Job
- `POST` `/v1/jobs/settlements/payouts` — Run Settlement Payouts Job
- `POST` `/v1/jobs/settlements/run` — Run Settlements Job

## kyc (12)

- `POST` `/v1/kyc/cases` — Submit Kyc Case
- `POST` `/v1/kyc/cases/{case_id}/docs/{doc_id}/upload` — Upload Kyc Document
- `GET` `/v1/kyc/me` — Kyc Me
- `POST` `/v1/kyc/sessions` — Create Kyc Session
- `GET` `/v1/kyc/sessions/oauth/callback` — Digilocker Oauth Callback
- `GET` `/v1/kyc/sessions/{session_id}` — Get Kyc Session
- `POST` `/v1/kyc/sessions/{session_id}/aadhaar-otp` — Send Aadhaar Otp
- `POST` `/v1/kyc/sessions/{session_id}/aadhaar-verify` — Verify Aadhaar Otp
- `GET` `/v1/kyc/sessions/{session_id}/documents` — List Session Documents
- `POST` `/v1/kyc/sessions/{session_id}/provider-callback` — Kyc Provider Callback
- `POST` `/v1/kyc/sessions/{session_id}/refresh` — Refresh Kyc Session
- `GET` `/v1/kyc/status` — Kyc Status

## land (79)

- `GET` `/v1/land/analytics` — Get Landlord Analytics
- `GET` `/v1/land/leads` — List Leads
- `DELETE` `/v1/land/leads/{lead_id}` — Delete Lead
- `POST` `/v1/land/leads/{lead_id}/notes` — Add Lead Note
- `POST` `/v1/land/leads/{lead_id}/status` — Update Lead Status
- `POST` `/v1/land/lease-renewals/{renewal_id}/respond` — Respond Renewal
- `GET` `/v1/land/lease-requests` — List Lease Requests
- `POST` `/v1/land/lease-requests` — Create Lease Request
- `GET` `/v1/land/lease-requests/mine` — My Sent Lease Requests
- `POST` `/v1/land/lease-requests/{request_id}/accept` — Accept Lease Request
- `POST` `/v1/land/lease-requests/{request_id}/accept-contact` — Accept Contact Request
- `POST` `/v1/land/lease-requests/{request_id}/counter` — Counter Lease Request
- `POST` `/v1/land/lease-requests/{request_id}/outcome` — Record Lease Outcome
- `POST` `/v1/land/lease-requests/{request_id}/reject` — Reject Lease Request
- `GET` `/v1/land/leases` — List Leases
- `POST` `/v1/land/leases` — Create Lease
- `DELETE` `/v1/land/leases/{lease_id}` — Delete Lease
- `PUT` `/v1/land/leases/{lease_id}` — Update Lease
- `GET` `/v1/land/leases/{lease_id}/agreement-pdf` — Lease Agreement Pdf
- `POST` `/v1/land/leases/{lease_id}/chat-room` — Lease Chat Room
- `POST` `/v1/land/leases/{lease_id}/disputes` — Open Lease Dispute
- `POST` `/v1/land/leases/{lease_id}/escrow/fund` — Fund Lease Escrow
- `POST` `/v1/land/leases/{lease_id}/esign` — Esign Lease
- `GET` `/v1/land/leases/{lease_id}/handover` — Lease Handovers
- `POST` `/v1/land/leases/{lease_id}/handover` — Record Handover
- `GET` `/v1/land/leases/{lease_id}/harvest-declarations` — List Harvest Declarations
- `POST` `/v1/land/leases/{lease_id}/harvest-declarations` — Declare Harvest
- `POST` `/v1/land/leases/{lease_id}/harvest-declarations/{decl_id}/settle` — Settle Harvest Declaration
- `GET` `/v1/land/leases/{lease_id}/ledger` — Rent Ledger Export
- `GET` `/v1/land/leases/{lease_id}/milestones` — Get Lease Milestones
- `POST` `/v1/land/leases/{lease_id}/milestones` — Update Lease Milestone
- `POST` `/v1/land/leases/{lease_id}/milestones/{index}/release` — Release Lease Milestone
- `GET` `/v1/land/leases/{lease_id}/payments` — List Payments
- `POST` `/v1/land/leases/{lease_id}/payments` — Add Payment
- `POST` `/v1/land/leases/{lease_id}/renew` — Propose Renewal
- `GET` `/v1/land/leases/{lease_id}/renewals` — Lease Renewals
- `POST` `/v1/land/leases/{lease_id}/terminate` — Terminate Lease
- `GET` `/v1/land/listings` — Browse Listings
- `POST` `/v1/land/listings` — Create Listing
- `GET` `/v1/land/listings/mine` — My Listings
- `DELETE` `/v1/land/listings/{listing_id}` — Delete Listing
- `GET` `/v1/land/listings/{listing_id}` — Listing Detail
- `PUT` `/v1/land/listings/{listing_id}` — Update Listing
- `PUT` `/v1/land/listings/{listing_id}/availability` — Set Listing Availability
- `POST` `/v1/land/listings/{listing_id}/boost` — Boost Listing
- `POST` `/v1/land/listings/{listing_id}/documents` — Submit Land Documents
- `POST` `/v1/land/listings/{listing_id}/photos` — Add Listing Photo
- `DELETE` `/v1/land/listings/{listing_id}/photos/{photo_id}` — Delete Listing Photo
- `GET` `/v1/land/listings/{listing_id}/reviews` — Listing Reviews
- `POST` `/v1/land/listings/{listing_id}/reviews` — Review Listing
- `DELETE` `/v1/land/listings/{listing_id}/save` — Unsave Listing
- `POST` `/v1/land/listings/{listing_id}/save` — Save Listing
- `POST` `/v1/land/listings/{listing_id}/verify-documents` — Verify Land Documents
- `POST` `/v1/land/listings/{listing_id}/view` — Record Listing View
- `DELETE` `/v1/land/listings/{listing_id}/waitlist` — Leave Waitlist
- `POST` `/v1/land/listings/{listing_id}/waitlist` — Join Waitlist
- `GET` `/v1/land/plots` — List Plots
- `POST` `/v1/land/plots` — Create Plot
- `DELETE` `/v1/land/plots/{plot_id}` — Delete Plot
- `PUT` `/v1/land/plots/{plot_id}` — Update Plot
- `GET` `/v1/land/plots/{plot_id}/expenses` — List Plot Expenses
- `POST` `/v1/land/plots/{plot_id}/expenses` — Add Plot Expense
- `GET` `/v1/land/price-suggestion` — Price Suggestion
- `GET` `/v1/land/profit-dashboard` — Profit Dashboard
- `GET` `/v1/land/profit-dashboard/export` — Profit Dashboard Export
- `GET` `/v1/land/rent-payments/{payment_id}/receipt` — Rent Payment Receipt
- `GET` `/v1/land/rent/dues` — My Rent Dues
- `POST` `/v1/land/reports` — Report Land Issue
- `POST` `/v1/land/requirements` — Create Land Requirement
- `GET` `/v1/land/requirements/browse` — Browse Land Requirements
- `GET` `/v1/land/requirements/mine` — My Land Requirements
- `GET` `/v1/land/requirements/responded` — My Requirement Responses
- `DELETE` `/v1/land/requirements/{requirement_id}` — Close Land Requirement
- `POST` `/v1/land/requirements/{requirement_id}/respond` — Respond To Land Requirement
- `GET` `/v1/land/saved-listings` — Saved Listings
- `GET` `/v1/land/settlements` — Land Settlements
- `GET` `/v1/land/summary` — Landlord Summary
- `GET` `/v1/land/tenancies` — My Tenancies
- `GET` `/v1/land/waitlist/mine` — My Waitlist

## land-records (3)

- `GET` `/v1/land-records/search` — Search Records
- `POST` `/v1/land-records/{record_id}/import` — Import Record
- `GET` `/v1/land-records/{record_id}/pdf` — Get Record Pdf

## leads (5)

- `POST` `/v1/leads` — Create Lead
- `GET` `/v1/leads/mine` — List My Leads
- `PATCH` `/v1/leads/{lead_id}` — Update Lead Status
- `POST` `/v1/leads/{lead_id}/outcome` — Record Lead Outcome
- `POST` `/v1/leads/{lead_id}/unlock` — Unlock Lead Contact

## livestock (106)

- `GET` `/v1/dairy-products` — List Dairy Products
- `POST` `/v1/dairy-products/{product_id}/order` — Order Dairy
- `GET` `/v1/gaushalas` — List Gaushalas
- `POST` `/v1/gaushalas/{gaushala_id}/manure-order` — Order Manure
- `GET` `/v1/livestock/animals` — List Animals
- `POST` `/v1/livestock/animals` — Register Animal
- `GET` `/v1/livestock/animals/{animal_id}` — Get Animal
- `GET` `/v1/livestock/animals/{animal_id}/logs` — List Animal Logs
- `POST` `/v1/livestock/animals/{animal_id}/logs` — Add Animal Log
- `GET` `/v1/livestock/appointments` — List My Appointments
- `POST` `/v1/livestock/appointments` — Create Appointment
- `POST` `/v1/livestock/appointments/{appt_id}/pay` — Pay Appointment Fee
- `POST` `/v1/livestock/appointments/{appt_id}/pay/verify` — Verify Appointment Fee
- `POST` `/v1/livestock/appointments/{appt_id}/status` — Update Appointment Status
- `GET` `/v1/livestock/breeding` — List Breeding Cycles
- `POST` `/v1/livestock/breeding` — Record Breeding
- `PUT` `/v1/livestock/breeding/{cycle_id}/status` — Update Breeding Status
- `GET` `/v1/livestock/dairy/agents` — List Dairy Agents
- `POST` `/v1/livestock/dairy/agents` — Create Dairy Agent
- `DELETE` `/v1/livestock/dairy/agents/{agent_uid}` — Deactivate Dairy Agent
- `PUT` `/v1/livestock/dairy/agents/{agent_uid}` — Update Dairy Agent
- `GET` `/v1/livestock/dairy/analytics` — Dairy Analytics
- `GET` `/v1/livestock/dairy/farmer/analytics` — Farmer Analytics
- `GET` `/v1/livestock/dairy/farmer/payments` — Farmer Payments
- `GET` `/v1/livestock/dairy/farmer/slips` — Farmer Slips
- `GET` `/v1/livestock/dairy/members` — List Members
- `POST` `/v1/livestock/dairy/members` — Create Member
- `DELETE` `/v1/livestock/dairy/members/{member_id}` — Delete Member
- `PUT` `/v1/livestock/dairy/members/{member_id}` — Update Member
- `GET` `/v1/livestock/dairy/members/{member_id}/statement` — Member Statement
- `GET` `/v1/livestock/dairy/payments/batches` — List Payment Batches
- `POST` `/v1/livestock/dairy/payments/batches` — Generate Payment Batch
- `POST` `/v1/livestock/dairy/payments/batches/{batch_id}/mark-paid` — Mark Batch Paid
- `GET` `/v1/livestock/dairy/rate-chart` — Get Active Rate Chart
- `POST` `/v1/livestock/dairy/rate-chart` — Create Rate Chart
- `GET` `/v1/livestock/dairy/rate-chart/versions` — List Rate Chart Versions
- `PUT` `/v1/livestock/dairy/rate-chart/{chart_id}` — Update Rate Chart
- `GET` `/v1/livestock/dairy/reports/daily` — Daily Report
- `GET` `/v1/livestock/dairy/reports/pl` — Pl Report
- `GET` `/v1/livestock/dairy/sales/customers` — List Sale Customers
- `POST` `/v1/livestock/dairy/sales/customers` — Create Sale Customer
- `PUT` `/v1/livestock/dairy/sales/customers/{customer_id}` — Update Sale Customer
- `GET` `/v1/livestock/dairy/sales/orders` — List Sale Orders
- `POST` `/v1/livestock/dairy/sales/orders` — Create Sale Order
- `POST` `/v1/livestock/dairy/sales/orders/{order_id}/status` — Update Sale Order Status
- `GET` `/v1/livestock/dairy/sales/summary` — Sales Summary
- `GET` `/v1/livestock/dairy/stock/items` — List Stock Items
- `POST` `/v1/livestock/dairy/stock/items` — Create Stock Item
- `POST` `/v1/livestock/dairy/stock/items/{item_id}/adjust` — Adjust Stock Item
- `GET` `/v1/livestock/gaushala/adoptions` — List Cow Adoptions
- `POST` `/v1/livestock/gaushala/adoptions` — Adopt Cow
- `POST` `/v1/livestock/gaushala/adoptions/{adoption_id}/pay` — Pay Adoption
- `POST` `/v1/livestock/gaushala/adoptions/{adoption_id}/pay/verify` — Verify Adoption Payment
- `PUT` `/v1/livestock/gaushala/adoptions/{adoption_id}/status` — Update Adoption Status
- `GET` `/v1/livestock/gaushala/analytics` — Gaushala Analytics
- `GET` `/v1/livestock/gaushala/byproducts` — List Panchagavya Products
- `POST` `/v1/livestock/gaushala/byproducts` — Add Panchagavya Product
- `GET` `/v1/livestock/gaushala/cattle` — List Cattle
- `POST` `/v1/livestock/gaushala/cattle/{animal_id}/events` — Add Cattle Event
- `GET` `/v1/livestock/gaushala/dashboard` — Dashboard
- `GET` `/v1/livestock/gaushala/donations` — List Fodder Donations
- `POST` `/v1/livestock/gaushala/donations` — Donate Fodder
- `POST` `/v1/livestock/gaushala/donations/{donation_id}/pay` — Pay Donation
- `POST` `/v1/livestock/gaushala/donations/{donation_id}/pay/verify` — Verify Donation Payment
- `PUT` `/v1/livestock/gaushala/donations/{donation_id}/status` — Update Donation Status
- `GET` `/v1/livestock/gaushala/expenses` — List Expenses
- `POST` `/v1/livestock/gaushala/expenses` — Create Expense
- `GET` `/v1/livestock/gaushala/expenses/summary` — Expenses Summary
- `DELETE` `/v1/livestock/gaushala/expenses/{expense_id}` — Delete Expense
- `PUT` `/v1/livestock/gaushala/expenses/{expense_id}` — Update Expense
- `GET` `/v1/livestock/gaushala/mine` — Get My Gaushala
- `POST` `/v1/livestock/gaushala/profile` — Create Gaushala Profile
- `PUT` `/v1/livestock/gaushala/profile` — Update Gaushala Profile
- `GET` `/v1/livestock/gaushala/receipts` — List Receipts
- `GET` `/v1/livestock/gaushala/{gaushala_id}/transparency` — Gaushala Transparency
- `GET` `/v1/livestock/prescriptions` — List Prescriptions
- `POST` `/v1/livestock/prescriptions` — Create Prescription
- `GET` `/v1/livestock/procurement/collections` — List Milk Collections
- `POST` `/v1/livestock/procurement/collections` — Record Milk Collection
- `POST` `/v1/livestock/procurement/rate-calc` — Calculate Rate Chart
- `GET` `/v1/livestock/procurement/summary` — Get Procurement Summary
- `GET` `/v1/livestock/vet/campaigns` — List Campaigns
- `POST` `/v1/livestock/vet/campaigns` — Create Campaign
- `GET` `/v1/livestock/vet/campaigns/{campaign_id}` — Get Campaign
- `POST` `/v1/livestock/vet/campaigns/{campaign_id}/enroll` — Enroll Campaign
- `POST` `/v1/livestock/vet/campaigns/{campaign_id}/mark-vaccinated` — Mark Vaccinated
- `GET` `/v1/livestock/vet/records` — List Vet Records
- `POST` `/v1/livestock/vet/records` — Create Vet Record
- `GET` `/v1/livestock/vet/vaccinations` — List Vaccinations
- `POST` `/v1/livestock/vet/vaccinations` — Schedule Vaccination
- `POST` `/v1/livestock/vets/claim` — Claim Vet Profile
- `GET` `/v1/livestock/vets/managed` — List Managed Vets
- `POST` `/v1/livestock/vets/managed` — Create Managed Vet
- `DELETE` `/v1/livestock/vets/managed/{vet_id}` — Deactivate Managed Vet
- `PUT` `/v1/livestock/vets/managed/{vet_id}` — Update Managed Vet
- `POST` `/v1/livestock/vets/managed/{vet_id}/credential` — Update Vet Credential
- `GET` `/v1/livestock/vets/me` — My Vet Workspace
- `GET` `/v1/livestock/vets/me/appointments` — My Appointments
- `GET` `/v1/livestock/vets/me/earnings` — My Earnings
- `POST` `/v1/livestock/vets/me/payouts` — Request Payout
- `GET` `/v1/livestock/vets/me/schedule` — Get My Schedule
- `PUT` `/v1/livestock/vets/me/schedule` — Update My Schedule
- `GET` `/v1/livestock/vets/me/settlements` — My Settlements
- `GET` `/v1/nurseries` — List Nurseries
- `GET` `/v1/vets` — List Vets
- `POST` `/v1/vets/{vet_id}/book` — Book Vet

## loans (18)

- `GET` `/v1/loans/audit-logs` — Loan Audit Logs
- `GET` `/v1/loans/queue` — Review Queue
- `GET` `/v1/loans/stats` — Loan Stats
- `GET` `/v1/loans/{applicationId}` — Get Loan
- `POST` `/v1/loans/{applicationId}/approve` — Approve Loan
- `POST` `/v1/loans/{applicationId}/cancel` — Cancel Loan
- `POST` `/v1/loans/{applicationId}/disburse` — Disburse Loan
- `POST` `/v1/loans/{applicationId}/documents` — Upload Documents
- `POST` `/v1/loans/{applicationId}/documents/from-uploads` — Attach Uploaded Document
- `GET` `/v1/loans/{applicationId}/documents/{documentId}/download` — Download Document
- `GET` `/v1/loans/{applicationId}/farmer360` — Loan Farmer360
- `POST` `/v1/loans/{applicationId}/info-request` — Request Info
- `POST` `/v1/loans/{applicationId}/reject` — Reject Loan
- `GET` `/v1/loans/{applicationId}/repayments` — List Repayments
- `POST` `/v1/loans/{applicationId}/repayments` — Record Repayment
- `POST` `/v1/loans/{applicationId}/respond` — Respond Loan
- `POST` `/v1/loans/{applicationId}/review` — Review Loan
- `GET` `/v1/loans/{applicationId}/schedule` — Loan Schedule

## lots (10)

- `GET` `/v1/market/lots` — List Lots
- `POST` `/v1/market/lots` — Create Lot
- `GET` `/v1/market/lots/browse` — Browse Lots
- `DELETE` `/v1/market/lots/{lot_id}` — Withdraw Lot
- `GET` `/v1/market/lots/{lot_id}` — Get Lot
- `PUT` `/v1/market/lots/{lot_id}` — Update Lot
- `POST` `/v1/market/lots/{lot_id}/mark-sold` — Mark Lot Sold
- `GET` `/v1/market/lots/{lot_id}/offers` — Lot Offer Board
- `POST` `/v1/market/lots/{lot_id}/relist` — Relist Lot
- `POST` `/v1/market/lots/{lot_id}/submit-for-review` — Submit Lot For Review

## mandi (12)

- `GET` `/v1/mandi/analytics/movers` — Analytics Movers
- `GET` `/v1/mandi/compare` — Compare
- `GET` `/v1/mandi/forecast` — Forecast
- `GET` `/v1/mandi/list` — Mandi List
- `GET` `/v1/mandi/live` — Live Prices
- `GET` `/v1/mandi/live/filters` — Live Filters
- `POST` `/v1/mandi/live/refresh` — Live Refresh
- `GET` `/v1/mandi/prices` — List Prices
- `GET` `/v1/mandi/prices/history` — Price History
- `GET` `/v1/mandi/public/live` — Public Live Prices
- `POST` `/v1/mandi/smart-select` — Smart Select
- `GET` `/v1/mandi/vyapari-rates` — Vyapari Rates

## marketplace (9)

- `GET` `/v1/cart` — Get Cart
- `POST` `/v1/cart/items` — Add Cart Item
- `DELETE` `/v1/cart/items/{product_id}` — Delete Cart Item
- `PUT` `/v1/cart/items/{product_id}` — Update Cart Item
- `GET` `/v1/products` — List Products
- `GET` `/v1/products/{product_id}` — Get Product
- `GET` `/v1/products/{product_id}/certificate` — Get Certificate
- `GET` `/v1/products/{product_id}/reviews` — List Reviews
- `POST` `/v1/products/{product_id}/reviews` — Upsert Review

## milk-seller (18)

- `GET` `/v1/milk-seller/analytics` — Milk Seller Analytics
- `GET` `/v1/milk-seller/bills` — List Bills
- `POST` `/v1/milk-seller/bills/generate` — Generate Bill
- `GET` `/v1/milk-seller/bills/{bill_id}` — Get Bill
- `POST` `/v1/milk-seller/bills/{bill_id}/payments` — Record Bill Payment
- `POST` `/v1/milk-seller/bills/{bill_id}/send` — Send Bill
- `GET` `/v1/milk-seller/clients` — List Clients
- `POST` `/v1/milk-seller/clients` — Create Client
- `DELETE` `/v1/milk-seller/clients/{client_id}` — Archive Client
- `GET` `/v1/milk-seller/clients/{client_id}` — Get Client
- `PUT` `/v1/milk-seller/clients/{client_id}` — Update Client
- `GET` `/v1/milk-seller/clients/{client_id}/calendar` — Client Calendar
- `GET` `/v1/milk-seller/deliveries` — List Deliveries
- `POST` `/v1/milk-seller/deliveries` — Record Delivery
- `POST` `/v1/milk-seller/deliveries/bulk` — Record Bulk Deliveries
- `DELETE` `/v1/milk-seller/deliveries/{entry_id}` — Delete Delivery
- `GET` `/v1/milk-seller/deliveries/{entry_id}` — Get Delivery
- `PUT` `/v1/milk-seller/deliveries/{entry_id}` — Update Delivery

## milk-vendor (31)

- `GET` `/v1/milk-vendor/bills` — List Bills
- `POST` `/v1/milk-vendor/bills` — Generate Bill
- `POST` `/v1/milk-vendor/bills/preview` — Preview Bill
- `GET` `/v1/milk-vendor/bills/{bill_id}` — Get Bill
- `POST` `/v1/milk-vendor/bills/{bill_id}/cancel` — Cancel Bill
- `GET` `/v1/milk-vendor/bills/{bill_id}/pdf` — Bill Pdf
- `POST` `/v1/milk-vendor/bills/{bill_id}/revise` — Revise Bill
- `POST` `/v1/milk-vendor/bills/{bill_id}/share-event` — Bill Share Event
- `POST` `/v1/milk-vendor/bills/{bill_id}/share-link` — Bill Share Link
- `GET` `/v1/milk-vendor/clients` — List Clients
- `POST` `/v1/milk-vendor/clients` — Create Client
- `GET` `/v1/milk-vendor/clients/{client_id}` — Get Client
- `PATCH` `/v1/milk-vendor/clients/{client_id}` — Update Client
- `POST` `/v1/milk-vendor/clients/{client_id}/deactivate` — Deactivate Client
- `POST` `/v1/milk-vendor/clients/{client_id}/pause` — Pause Client
- `POST` `/v1/milk-vendor/clients/{client_id}/resume` — Resume Client
- `GET` `/v1/milk-vendor/deliveries` — List Deliveries
- `POST` `/v1/milk-vendor/deliveries` — Create Delivery
- `POST` `/v1/milk-vendor/deliveries/bulk` — Bulk Deliveries
- `PATCH` `/v1/milk-vendor/deliveries/{delivery_id}` — Correct Delivery
- `GET` `/v1/milk-vendor/payments` — List Payments
- `POST` `/v1/milk-vendor/payments` — Record Payment
- `POST` `/v1/milk-vendor/payments/{payment_id}/void` — Void Payment
- `GET` `/v1/milk-vendor/products` — List Products
- `POST` `/v1/milk-vendor/products` — Create Product
- `PATCH` `/v1/milk-vendor/products/{product_id}` — Update Product
- `GET` `/v1/milk-vendor/profile` — Get Profile
- `PUT` `/v1/milk-vendor/profile` — Put Profile
- `GET` `/v1/milk-vendor/rates` — List Rates
- `POST` `/v1/milk-vendor/rates` — Create Rate
- `GET` `/v1/milk-vendor/today` — Today

## milk-vendor-public (2)

- `GET` `/v1/public/milk-bills/{token}` — Public Bill
- `GET` `/v1/public/milk-bills/{token}/pdf` — Public Bill Pdf

## my-products (4)

- `GET` `/v1/my-products` — List My Products
- `POST` `/v1/my-products` — Create Product
- `DELETE` `/v1/my-products/{product_id}` — Delete Product
- `PUT` `/v1/my-products/{product_id}` — Update Product

## notifications (7)

- `GET` `/v1/notifications` — List Notifications
- `POST` `/v1/notifications` — Create Notification
- `GET` `/v1/notifications/preferences` — Get Notification Preferences
- `PUT` `/v1/notifications/preferences` — Put Notification Preferences
- `POST` `/v1/notifications/read` — Read Batch
- `PUT` `/v1/notifications/read-all` — Read All
- `POST` `/v1/notifications/{notification_id}/read` — Read One

## nursery (24)

- `GET` `/v1/nursery/ai-insights` — Get Nursery Ai Insights
- `GET` `/v1/nursery/batches` — List Nursery Batches
- `POST` `/v1/nursery/batches` — Create Nursery Batch
- `POST` `/v1/nursery/batches/{batch_id}/stock-out` — Record Stock Out
- `GET` `/v1/nursery/dashboard` — Get Nursery Dashboard
- `GET` `/v1/nursery/offers` — List Nursery Offers
- `POST` `/v1/nursery/offers` — Create Nursery Offer
- `DELETE` `/v1/nursery/offers/{offer_id}` — Delete Nursery Offer
- `GET` `/v1/nursery/orders` — List Nursery Orders
- `GET` `/v1/nursery/orders/{order_id}` — Get Nursery Order Detail
- `GET` `/v1/nursery/orders/{order_id}/invoice` — Get Order Invoice
- `POST` `/v1/nursery/orders/{order_id}/status` — Update Nursery Order Status
- `GET` `/v1/nursery/payouts` — Get Nursery Payouts
- `GET` `/v1/nursery/payouts/export` — Export Payouts Csv
- `POST` `/v1/nursery/payouts/request` — Request Nursery Payout
- `GET` `/v1/nursery/plants` — List Nursery Plants
- `POST` `/v1/nursery/plants` — Create Nursery Plant
- `DELETE` `/v1/nursery/plants/{plant_id}` — Delete Nursery Plant
- `GET` `/v1/nursery/plants/{plant_id}` — Get Nursery Plant
- `PUT` `/v1/nursery/plants/{plant_id}` — Update Nursery Plant
- `GET` `/v1/nursery/profile` — Get Nursery Profile
- `PUT` `/v1/nursery/profile` — Update Nursery Profile
- `GET` `/v1/nursery/ratings` — List Nursery Ratings
- `GET` `/v1/nursery/stock/alerts` — Get Stock Alerts

## offers (8)

- `POST` `/v1/offers` — Create Offer
- `GET` `/v1/offers/mine` — List My Offers
- `GET` `/v1/offers/{offer_id}` — Get Offer
- `POST` `/v1/offers/{offer_id}/accept` — Accept Offer
- `POST` `/v1/offers/{offer_id}/agreement/cancel` — Cancel Agreement
- `POST` `/v1/offers/{offer_id}/counter` — Counter Offer
- `POST` `/v1/offers/{offer_id}/reject` — Reject Offer
- `POST` `/v1/offers/{offer_id}/withdraw` — Withdraw Offer

## orders (15)

- `GET` `/v1/orders` — List Orders
- `POST` `/v1/orders` — Place Order
- `GET` `/v1/orders/{order_id}` — Get Order
- `GET` `/v1/orders/{order_id}/bnpl-schedule` — Get Bnpl Schedule
- `POST` `/v1/orders/{order_id}/cancel` — Cancel Order
- `GET` `/v1/orders/{order_id}/invoice.pdf` — Order Invoice Pdf
- `POST` `/v1/orders/{order_id}/pay` — Pay Order
- `GET` `/v1/orders/{order_id}/payment-status` — Order Payment Status
- `POST` `/v1/orders/{order_id}/reorder` — Reorder Order
- `POST` `/v1/orders/{order_id}/return` — Request Return
- `PATCH` `/v1/orders/{order_id}/status` — Patch Order Status
- `GET` `/v1/orders/{order_id}/timeline` — Order Timeline
- `POST` `/v1/payments/razorpay/order` — Razorpay Order
- `POST` `/v1/payments/razorpay/refund` — Razorpay Refund
- `POST` `/v1/payments/razorpay/verify` — Razorpay Verify

## partner (2)

- `GET` `/v1/partner/advisory/saturation` — Partner Saturation
- `GET` `/v1/partner/mandi/prices` — Partner Mandi Prices

## payments (7)

- `POST` `/v1/payments/order` — Create Payment Order
- `GET` `/v1/payments/transactions` — List Transactions
- `POST` `/v1/payments/verify` — Verify Payment
- `POST` `/v1/payments/webhook` — Razorpay Webhook
- `GET` `/v1/payments/{payment_id}/receipt.pdf` — Download Payment Receipt
- `POST` `/v1/payments/{payment_id}/refund` — Refund Payment
- `POST` `/v1/payments/{payment_id}/refund-request` — Request Refund

## pickup (1)

- `GET` `/v1/pickup/agents` — List Pickup Agents

## pnl (7)

- `POST` `/v1/pnl/break-even` — Break Even
- `GET` `/v1/pnl/crops` — List Crops
- `POST` `/v1/pnl/crops/{crop_id}/expenses` — Add Expense
- `GET` `/v1/pnl/dashboard` — Pnl Dashboard
- `GET` `/v1/pnl/export/tally` — Pnl Export Tally
- `GET` `/v1/pnl/report.pdf` — Pnl Report Pdf
- `GET` `/v1/pnl/summary` — Pnl Summary

## post-harvest (24)

- `GET` `/v1/post-harvest/bookings/{booking_id}` — Get Booking Detail
- `POST` `/v1/post-harvest/bookings/{booking_id}/request-release` — Request Booking Release
- `GET` `/v1/post-harvest/cold-storage` — List Cold Storage
- `GET` `/v1/post-harvest/cold-storage/{facility_id}` — Get Cold Storage Detail
- `POST` `/v1/post-harvest/cold-storage/{facility_id}/apply` — Apply Cold Storage
- `POST` `/v1/post-harvest/cold-storage/{facility_id}/book` — Book Cold Storage
- `POST` `/v1/post-harvest/grade` — Grade Produce
- `GET` `/v1/post-harvest/provider/bookings` — Provider List Bookings
- `GET` `/v1/post-harvest/provider/bookings/{booking_id}` — Provider Get Booking
- `POST` `/v1/post-harvest/provider/bookings/{booking_id}/inward` — Provider Gate Inward
- `POST` `/v1/post-harvest/provider/bookings/{booking_id}/release` — Provider Gate Release
- `POST` `/v1/post-harvest/provider/bookings/{booking_id}/review` — Provider Review Booking
- `GET` `/v1/post-harvest/provider/facilities` — Provider Get Facilities
- `POST` `/v1/post-harvest/provider/facilities` — Provider Create Facility
- `PUT` `/v1/post-harvest/provider/facilities/{facility_id}` — Provider Update Facility
- `POST` `/v1/post-harvest/provider/facilities/{facility_id}/chambers` — Provider Add Chamber
- `GET` `/v1/post-harvest/provider/fees` — Provider List Fees
- `POST` `/v1/post-harvest/provider/fees/{fee_id}/pay` — Provider Pay Fee
- `POST` `/v1/post-harvest/provider/fees/{fee_id}/pay/verify` — Provider Verify Fee Payment
- `GET` `/v1/post-harvest/provider/rent-ledger` — Provider Rent Ledger
- `GET` `/v1/post-harvest/provider/stats` — Get Provider Stats
- `GET` `/v1/post-harvest/receipts` — List My Receipts
- `GET` `/v1/post-harvest/receipts/{receipt_number}` — Get Warehouse Receipt
- `GET` `/v1/post-harvest/receipts/{receipt_number}/certificate` — Get Receipt Certificate

## price-alerts (3)

- `GET` `/v1/price-alerts` — List Alerts
- `POST` `/v1/price-alerts` — Create Alert
- `DELETE` `/v1/price-alerts/{alert_id}` — Delete Alert

## privacy (2)

- `POST` `/v1/users/me/data-export` — Request Data Export
- `GET` `/v1/users/me/data-export/latest` — Latest Data Export

## product-alerts (3)

- `GET` `/v1/customer/product-alerts` — List Product Alerts
- `POST` `/v1/customer/product-alerts` — Subscribe Product Alert
- `DELETE` `/v1/customer/product-alerts/{product_id}` — Unsubscribe Product Alert

## purchases (23)

- `GET` `/v1/purchases` — List Purchases
- `POST` `/v1/purchases` — Create Purchase
- `GET` `/v1/purchases/{purchase_id}` — Get Purchase
- `POST` `/v1/purchases/{purchase_id}/advance` — Pay Advance
- `POST` `/v1/purchases/{purchase_id}/cancel` — Cancel Purchase
- `GET` `/v1/purchases/{purchase_id}/chat-room` — Purchase Chat Room
- `POST` `/v1/purchases/{purchase_id}/deliver` — Deliver Purchase
- `POST` `/v1/purchases/{purchase_id}/dispatch` — Dispatch Purchase
- `GET` `/v1/purchases/{purchase_id}/disputes` — List Purchase Disputes
- `POST` `/v1/purchases/{purchase_id}/disputes` — Open Purchase Dispute
- `POST` `/v1/purchases/{purchase_id}/disputes/{dispute_id}/evidence` — Add Purchase Dispute Evidence
- `POST` `/v1/purchases/{purchase_id}/escrow/fund` — Fund Escrow
- `GET` `/v1/purchases/{purchase_id}/handover-otp` — Reveal Handover Otp
- `POST` `/v1/purchases/{purchase_id}/handover/verify` — Verify Handover
- `GET` `/v1/purchases/{purchase_id}/invoice` — Get Invoice
- `GET` `/v1/purchases/{purchase_id}/invoice.pdf` — Purchase Gst Invoice Pdf
- `POST` `/v1/purchases/{purchase_id}/pay` — Record Payment
- `POST` `/v1/purchases/{purchase_id}/pickup` — Schedule Pickup
- `POST` `/v1/purchases/{purchase_id}/qc` — Record Qc
- `POST` `/v1/purchases/{purchase_id}/qc/photos` — Upload Qc Photo
- `POST` `/v1/purchases/{purchase_id}/rate` — Rate Counterparty
- `GET` `/v1/purchases/{purchase_id}/receipt` — Get Receipt
- `POST` `/v1/purchases/{purchase_id}/resolve` — Resolve Dispute

## ratings (5)

- `POST` `/v1/ratings` — Create Rating
- `GET` `/v1/ratings/given` — Ratings Given
- `GET` `/v1/ratings/mine` — My Ratings
- `GET` `/v1/ratings/pending` — List Pending Ratings
- `POST` `/v1/ratings/{rating_id}/reply` — Reply To Rating

## reference (7)

- `GET` `/v1/geo/reverse` — Reverse Geocode
- `GET` `/v1/languages` — Languages
- `GET` `/v1/reference/crops-suggest` — Crops Suggest
- `GET` `/v1/reference/district-crops` — District Crops
- `GET` `/v1/reference/msp` — Msp Reference
- `GET` `/v1/regions/crops` — Region Crops
- `GET` `/v1/states` — States

## referrals (3)

- `GET` `/v1/referrals` — Get Referrals
- `POST` `/v1/referrals/invite` — Invite Farmer
- `GET` `/v1/referrals/summary` — Get Referrals

## resale (6)

- `GET` `/v1/resale-listings` — Browse Listings
- `POST` `/v1/resale-listings` — Create Listing
- `GET` `/v1/resale-listings/mine` — My Listings
- `DELETE` `/v1/resale-listings/{listing_id}` — Close Listing
- `GET` `/v1/resale-listings/{listing_id}` — Get Listing
- `POST` `/v1/resale-listings/{listing_id}/book` — Book Listing

## saved-searches (5)

- `GET` `/v1/saved-searches` — List Saved Searches
- `POST` `/v1/saved-searches` — Create Saved Search
- `DELETE` `/v1/saved-searches/{search_id}` — Delete Saved Search
- `GET` `/v1/saved-searches/{search_id}` — Get Saved Search
- `POST` `/v1/saved-searches/{search_id}/alerts` — Configure Search Alerts

## schemes (6)

- `GET` `/v1/schemes` — List Schemes
- `POST` `/v1/schemes/deadline-reminders` — Deadline Reminders
- `GET` `/v1/schemes/matches` — List Matches
- `GET` `/v1/schemes/portals` — List Portals
- `GET` `/v1/schemes/{scheme_id}` — Scheme Detail
- `POST` `/v1/schemes/{scheme_id}/apply` — Apply Scheme

## search (1)

- `GET` `/v1/search` — Global Search

## seller (42)

- `GET` `/v1/seller/bulk-orders` — List Bulk Orders
- `POST` `/v1/seller/bulk-orders` — Post Bulk Order
- `GET` `/v1/seller/buyer-directory` — Buyer Directory
- `GET` `/v1/seller/buyers` — Seller Buyer Directory
- `GET` `/v1/seller/cashflow` — Seller Cashflow
- `GET` `/v1/seller/dashboard` — Seller Dashboard
- `GET` `/v1/seller/forecast` — Get Forecast
- `GET` `/v1/seller/gst-reports` — Get Gst Reports
- `GET` `/v1/seller/ledgers` — List Buyer Ledgers
- `POST` `/v1/seller/ledgers` — Add Ledger Entry
- `GET` `/v1/seller/orders` — List Seller Orders
- `PATCH` `/v1/seller/orders/{order_id}/status` — Patch Seller Order Status
- `GET` `/v1/seller/procurement` — List Procurement Lots
- `POST` `/v1/seller/procurement` — Create Procurement Lot
- `GET` `/v1/seller/procurement/mine` — My Procurement Payments
- `GET` `/v1/seller/procurement/mine/{payment_id}/receipt` — Procurement Receipt
- `POST` `/v1/seller/procurement/{lot_id}/pay` — Mark Procurement Paid
- `POST` `/v1/seller/procurement/{lot_id}/payment-status` — Set Procurement Payment Status
- `GET` `/v1/seller/products` — List My Products
- `POST` `/v1/seller/products` — Create Product
- `PUT` `/v1/seller/products/{product_id}` — Update Product
- `GET` `/v1/seller/profile` — Get Seller Profile
- `PUT` `/v1/seller/profile` — Put Seller Profile
- `GET` `/v1/seller/purchases/{purchase_id}/commission-invoice` — Get Purchase Commission Invoice
- `POST` `/v1/seller/rates` — Post Rate
- `GET` `/v1/seller/rates/my` — My Rates
- `PATCH` `/v1/seller/rates/{rate_id}` — Edit Rate
- `GET` `/v1/seller/sales` — List Sales
- `POST` `/v1/seller/sales` — Create Sale Entry
- `GET` `/v1/seller/sales/{sale_id}/invoice.pdf` — Sale Gst Invoice
- `GET` `/v1/seller/settlements` — Seller Settlements
- `GET` `/v1/seller/sourcing-recommendations` — Sourcing Recommendations
- `GET` `/v1/seller/stock` — List Stock
- `POST` `/v1/seller/stock` — Add Manual Stock
- `POST` `/v1/seller/stock/from-purchase/{purchase_id}` — Stock From Purchase
- `POST` `/v1/seller/stock/{stock_id}/adjust` — Adjust Stock
- `GET` `/v1/seller/tds-statements` — List Tds Statements
- `GET` `/v1/seller/tds-statements/statement.pdf` — Tds Statement Pdf
- `POST` `/v1/seller/team/invites` — Invite Team Member
- `GET` `/v1/seller/team/members` — List Team Members
- `DELETE` `/v1/seller/team/members/{member_id}` — Remove Team Member
- `PUT` `/v1/seller/team/members/{member_id}/role` — Update Team Member Role

## settlements (5)

- `GET` `/v1/broker/settlements` — Broker Settlements
- `GET` `/v1/equipment/settlements` — Equipment Settlements
- `GET` `/v1/settlements/holds` — List Settlement Holds
- `POST` `/v1/settlements/holds/{line_id}/reject` — Reject Settlement Hold
- `POST` `/v1/settlements/holds/{line_id}/release` — Release Settlement Hold

## soil-tests (2)

- `GET` `/v1/soil-tests` — List Soil Tests
- `POST` `/v1/soil-tests/book` — Book Soil Test

## specs (2)

- `GET` `/v1/specs` — List Specs
- `POST` `/v1/specs` — Create Spec

## support (1)

- `POST` `/v1/support/ask` — Ask Support

## sync (1)

- `POST` `/v1/sync` — Replay

## tasks (5)

- `GET` `/v1/tasks` — List Tasks
- `GET` `/v1/tasks/summary` — Tasks Summary
- `GET` `/v1/tasks/today` — Tasks Today
- `POST` `/v1/tasks/{task_id}/dismiss` — Dismiss Task
- `POST` `/v1/tasks/{task_id}/done` — Complete Task

## teachers (37)

- `GET` `/v1/teachers` — List Teachers
- `GET` `/v1/teachers/analytics` — Get Teacher Analytics
- `GET` `/v1/teachers/assignments` — List Practical Assignments
- `POST` `/v1/teachers/assignments/{assignment_id}/grade` — Grade Assignment
- `PUT` `/v1/teachers/availability` — Update Availability
- `GET` `/v1/teachers/batches` — List Teacher Batches
- `POST` `/v1/teachers/batches` — Create Teacher Batch
- `POST` `/v1/teachers/batches/{batch_id}/sessions` — Create Batch Session
- `GET` `/v1/teachers/certificates/verify/{certificate_id}` — Verify Certificate Public
- `GET` `/v1/teachers/certificates/{certificate_id}/download` — Download Certificate
- `POST` `/v1/teachers/certificates/{certificate_id}/revoke` — Revoke Certificate
- `POST` `/v1/teachers/chat/open` — Open Student Chat
- `GET` `/v1/teachers/chat/rooms` — List Student Chat Rooms
- `GET` `/v1/teachers/commission-structure` — Teacher Commission Structure
- `POST` `/v1/teachers/courses/create` — Create Course
- `GET` `/v1/teachers/courses/mine` — List My Courses
- `GET` `/v1/teachers/courses/{course_id}/announcements` — List Course Announcements
- `POST` `/v1/teachers/courses/{course_id}/announcements` — Post Course Announcement
- `GET` `/v1/teachers/courses/{course_id}/students` — List Course Students
- `POST` `/v1/teachers/courses/{course_id}/students/{student_id}/certificate` — Issue Student Certificate
- `GET` `/v1/teachers/earnings` — Get Instructor Earnings
- `GET` `/v1/teachers/enquiries` — List Teacher Enquiries
- `POST` `/v1/teachers/enquiries/{enquiry_id}/accept` — Accept Enquiry
- `POST` `/v1/teachers/enquiries/{enquiry_id}/counter` — Counter Enquiry
- `POST` `/v1/teachers/enquiries/{enquiry_id}/quote` — Quote Enquiry Fee
- `GET` `/v1/teachers/feedback` — Teacher Feedback
- `GET` `/v1/teachers/home` — Teacher Home
- `GET` `/v1/teachers/me` — Get My Teacher Profile
- `PUT` `/v1/teachers/me` — Update My Teacher Profile
- `POST` `/v1/teachers/me/credentials` — Upload Teacher Credential
- `GET` `/v1/teachers/payments/history` — Teacher Payment History
- `GET` `/v1/teachers/sessions/{session_id}/attendance` — Get Session Attendance
- `POST` `/v1/teachers/sessions/{session_id}/attendance` — Mark Session Attendance
- `GET` `/v1/teachers/students` — List All Teacher Students
- `GET` `/v1/teachers/students/{student_id}` — Teacher Student Detail
- `GET` `/v1/teachers/{teacher_id}` — Get Teacher Public Profile
- `GET` `/v1/teachers/{teacher_id}/card` — Teacher Card

## threads (1)

- `POST` `/v1/threads` — Create Thread

## transport (84)

- `GET` `/v1/transport/ai-insights` — Get Transport Ai Insights
- `GET` `/v1/transport/analytics` — Get Transport Analytics
- `GET` `/v1/transport/bookings` — List Bookings
- `POST` `/v1/transport/bookings` — Create Booking
- `GET` `/v1/transport/bookings/{booking_id}` — Get Booking Detail
- `PATCH` `/v1/transport/bookings/{booking_id}` — Update Booking
- `POST` `/v1/transport/bookings/{booking_id}/accept` — Accept Booking
- `POST` `/v1/transport/bookings/{booking_id}/assign-driver` — Assign Driver
- `GET` `/v1/transport/bookings/{booking_id}/bilty` — Get Digital Bilty
- `POST` `/v1/transport/bookings/{booking_id}/breakdown` — Report Breakdown
- `POST` `/v1/transport/bookings/{booking_id}/cancel` — Cancel Booking
- `POST` `/v1/transport/bookings/{booking_id}/confirm-delivery` — Confirm Delivery
- `GET` `/v1/transport/bookings/{booking_id}/expenses` — Get Trip Expenses
- `POST` `/v1/transport/bookings/{booking_id}/expenses` — Add Trip Expense
- `GET` `/v1/transport/bookings/{booking_id}/location` — Get Trip Location
- `POST` `/v1/transport/bookings/{booking_id}/location` — Update Trip Location
- `POST` `/v1/transport/bookings/{booking_id}/offer` — Create Booking Offer
- `GET` `/v1/transport/bookings/{booking_id}/offers` — List Booking Offers
- `POST` `/v1/transport/bookings/{booking_id}/offers/{offer_id}/accept` — Accept Booking Offer
- `POST` `/v1/transport/bookings/{booking_id}/offers/{offer_id}/counter` — Counter Booking Offer
- `POST` `/v1/transport/bookings/{booking_id}/offers/{offer_id}/decline` — Decline Booking Offer
- `GET` `/v1/transport/bookings/{booking_id}/pod-otp` — Reveal Pod Otp
- `POST` `/v1/transport/bookings/{booking_id}/rate-farmer` — Rate Farmer
- `POST` `/v1/transport/bookings/{booking_id}/rebook` — Rebook Trip
- `GET` `/v1/transport/bookings/{booking_id}/receipt` — Get Trip Receipt
- `GET` `/v1/transport/bookings/{booking_id}/receipt.pdf` — Get Trip Receipt Pdf
- `POST` `/v1/transport/bookings/{booking_id}/reject` — Reject Booking
- `GET` `/v1/transport/bookings/{booking_id}/reports` — List Trip Reports
- `POST` `/v1/transport/bookings/{booking_id}/reports` — Create Trip Report
- `POST` `/v1/transport/bookings/{booking_id}/reports/{report_id}/resolve` — Resolve Trip Report
- `GET` `/v1/transport/bookings/{booking_id}/route` — Get Booking Route
- `DELETE` `/v1/transport/bookings/{booking_id}/share` — Revoke Trip Share
- `POST` `/v1/transport/bookings/{booking_id}/share` — Create Trip Share
- `POST` `/v1/transport/bookings/{booking_id}/stops` — Add Booking Stops
- `POST` `/v1/transport/bookings/{booking_id}/stops/{stop_no}/pod` — Pod Booking Stop
- `POST` `/v1/transport/bookings/{booking_id}/verify-pod-otp` — Verify Pod Otp
- `POST` `/v1/transport/bookings/{booking_id}/waiting` — Log Waiting Event
- `POST` `/v1/transport/bookings/{booking_id}/weighbridge` — Record Weighbridge Slip
- `GET` `/v1/transport/compliance` — Transport Compliance
- `GET` `/v1/transport/dashboard` — Transporter Dashboard
- `GET` `/v1/transport/directory` — Transporter Directory
- `GET` `/v1/transport/drivers` — List Drivers
- `POST` `/v1/transport/drivers` — Create Driver
- `GET` `/v1/transport/drivers/{driver_id}/analytics` — Driver Analytics
- `POST` `/v1/transport/fare-estimate` — Fare Estimate
- `GET` `/v1/transport/fare-trends` — Fare Trends
- `GET` `/v1/transport/farmers/{farmer_id}/reputation` — Farmer Reputation
- `GET` `/v1/transport/favorites` — List Favorite Transporters
- `POST` `/v1/transport/favorites/{transporter_id}` — Toggle Favorite Transporter
- `POST` `/v1/transport/instant-bookings` — Create Instant Booking
- `GET` `/v1/transport/ledger/mine` — My Ledger Entries
- `GET` `/v1/transport/load-templates` — List Load Templates
- `POST` `/v1/transport/load-templates` — Create Load Template
- `DELETE` `/v1/transport/load-templates/{template_id}` — Delete Load Template
- `POST` `/v1/transport/load-templates/{template_id}/repeat` — Repeat Load Template
- `GET` `/v1/transport/loads` — List Open Loads
- `POST` `/v1/transport/loads` — Post Open Load
- `GET` `/v1/transport/loads/declines/mine` — My Load Declines
- `GET` `/v1/transport/loads/matched` — Matched Loads
- `GET` `/v1/transport/loads/mine` — List My Loads
- `GET` `/v1/transport/loads/my-bids` — List My Load Bids
- `GET` `/v1/transport/loads/{load_id}` — Get Open Load
- `POST` `/v1/transport/loads/{load_id}/accept-bid` — Accept Load Bid
- `POST` `/v1/transport/loads/{load_id}/bid` — Submit Load Bid
- `GET` `/v1/transport/loads/{load_id}/bids` — List Load Bids
- `POST` `/v1/transport/loads/{load_id}/bids/{bid_id}/counter` — Counter Load Bid
- `POST` `/v1/transport/loads/{load_id}/bids/{bid_id}/withdraw` — Withdraw Load Bid
- `POST` `/v1/transport/loads/{load_id}/cancel` — Cancel Open Load
- `POST` `/v1/transport/loads/{load_id}/decline` — Decline Open Load
- `GET` `/v1/transport/nearby-vehicles` — Nearby Vehicles
- `GET` `/v1/transport/profile` — Get Transporter Profile
- `PUT` `/v1/transport/profile` — Update Transporter Profile
- `GET` `/v1/transport/ratings` — My Transport Ratings
- `GET` `/v1/transport/ratings/given` — My Transport Ratings Given
- `GET` `/v1/transport/shared/{token}` — View Shared Trip
- `GET` `/v1/transport/trips/{trip_id}/return-loads` — List Return Loads
- `GET` `/v1/transport/vehicles` — List Vehicle Types
- `POST` `/v1/transport/vehicles` — Create Vehicle
- `GET` `/v1/transport/vehicles/my` — List My Vehicles
- `DELETE` `/v1/transport/vehicles/{vehicle_id}` — Delete Vehicle
- `PUT` `/v1/transport/vehicles/{vehicle_id}` — Update Vehicle
- `PUT` `/v1/transport/vehicles/{vehicle_id}/availability` — Set Availability
- `GET` `/v1/transport/vehicles/{vehicle_id}/calendar` — Vehicle Calendar
- `POST` `/v1/transport/vehicles/{vehicle_id}/location` — Update Vehicle Location

## tree (14)

- `GET` `/v1/tree/adoptions/mine` — List Adoptions
- `GET` `/v1/tree/articles` — List Articles
- `GET` `/v1/tree/biofuel` — List Biofuel
- `POST` `/v1/tree/carbon/estimate` — Estimate Carbon
- `GET` `/v1/tree/care-guides` — List Care Guides
- `GET` `/v1/tree/ngos` — List Ngos
- `POST` `/v1/tree/ngos/{ngo_id}/sapling-request` — Request Saplings
- `POST` `/v1/tree/plantations` — Register Plantation
- `GET` `/v1/tree/plantations/mine` — List My Plantations
- `GET` `/v1/tree/plantations/{plantation_id}` — Get Plantation
- `POST` `/v1/tree/plantations/{plantation_id}/logs` — Add Plantation Log
- `GET` `/v1/tree/sapling-requests/mine` — List My Sapling Requests
- `GET` `/v1/tree/schemes` — List Schemes
- `GET` `/v1/tree/species-suitability` — Get Species Suitability

## untagged (2)

- `GET` `/v1/debug/sentry-test` — Sentry Test
- `GET` `/v1/health` — Health

## uploads (1)

- `POST` `/v1/uploads` — Upload Files

## users (24)

- `DELETE` `/v1/users/me` — Delete Me
- `GET` `/v1/users/me` — Get Me
- `PUT` `/v1/users/me` — Put Me
- `GET` `/v1/users/me/blocks` — List Blocks
- `POST` `/v1/users/me/blocks` — Block User
- `DELETE` `/v1/users/me/blocks/{user_id}` — Unblock User
- `GET` `/v1/users/me/bookings` — Get My Bookings
- `GET` `/v1/users/me/consents` — Get My Consents
- `PUT` `/v1/users/me/consents` — Put My Consents
- `GET` `/v1/users/me/dashboard/{profile_type}` — Get Persona Dashboard
- `PUT` `/v1/users/me/farm-boundary` — Put Farm Boundary
- `PUT` `/v1/users/me/persona-setup` — Persona Setup
- `GET` `/v1/users/me/profiles` — Get My Profiles
- `POST` `/v1/users/me/profiles` — Link Profile
- `DELETE` `/v1/users/me/profiles/{profile_type}` — Unlink Profile
- `POST` `/v1/users/me/profiles/{profile_type}/activate` — Activate Profile
- `PUT` `/v1/users/me/profiles/{profile_type}/primary` — Set Primary Profile
- `PUT` `/v1/users/me/profiles/{profile_type}/visibility` — Set Profile Visibility
- `GET` `/v1/users/me/saved` — List Saved Items
- `POST` `/v1/users/me/saved` — Save Item
- `DELETE` `/v1/users/me/saved/{kind}/{ref_id}` — Unsave Item
- `GET` `/v1/users/me/settings` — Get My Settings
- `PUT` `/v1/users/me/settings` — Put My Settings
- `POST` `/v1/users/{user_id}/report` — Report User

## vault (3)

- `GET` `/v1/vault/documents` — List Documents
- `POST` `/v1/vault/documents` — Upload Document
- `DELETE` `/v1/vault/documents/{doc_id}` — Delete Document

## water (4)

- `GET` `/v1/water/canal-rotation` — Get Canal Rotation
- `GET` `/v1/water/groundwater` — Get Groundwater
- `POST` `/v1/water/pmksy-calculator` — Pmksy Calculator
- `GET` `/v1/water/schedule` — Get Schedule

## weather (1)

- `GET` `/v1/weather` — Get Weather

## wishlist (3)

- `GET` `/v1/wishlist` — Get Wishlist
- `POST` `/v1/wishlist/items` — Add Wishlist Item
- `DELETE` `/v1/wishlist/items/{product_id}` — Delete Wishlist Item

## women-hub (51)

- `GET` `/v1/women-hub/businesses` — Discover Businesses
- `GET` `/v1/women-hub/businesses/{business_id}` — Business Profile
- `POST` `/v1/women-hub/businesses/{business_id}/enquiries` — Post Requirement
- `POST` `/v1/women-hub/businesses/{business_id}/orders` — Place Order
- `POST` `/v1/women-hub/businesses/{business_id}/rate` — Rate Business
- `GET` `/v1/women-hub/enquiries` — My Enquiries
- `GET` `/v1/women-hub/orders` — My Orders
- `POST` `/v1/women-hub/orders/{order_id}/cancel` — Cancel Order
- `GET` `/v1/women/businesses` — My Businesses
- `POST` `/v1/women/businesses` — Create Business
- `POST` `/v1/women/businesses/enquiries/{enquiry_id}/respond` — Respond Enquiry
- `POST` `/v1/women/businesses/orders/{order_id}/status` — Update Order Status
- `DELETE` `/v1/women/businesses/{business_id}` — Delete Business
- `GET` `/v1/women/businesses/{business_id}` — My Business Detail
- `PUT` `/v1/women/businesses/{business_id}` — Update Business
- `GET` `/v1/women/businesses/{business_id}/customers` — List Customers
- `POST` `/v1/women/businesses/{business_id}/customers` — Add Customer
- `DELETE` `/v1/women/businesses/{business_id}/customers/{customer_id}` — Delete Customer
- `PUT` `/v1/women/businesses/{business_id}/customers/{customer_id}` — Update Customer
- `POST` `/v1/women/businesses/{business_id}/customers/{customer_id}/records` — Add Customer Record
- `DELETE` `/v1/women/businesses/{business_id}/customers/{customer_id}/records/{record_id}` — Delete Customer Record
- `PUT` `/v1/women/businesses/{business_id}/customers/{customer_id}/records/{record_id}` — Update Customer Record
- `GET` `/v1/women/businesses/{business_id}/enquiries` — Business Enquiries
- `GET` `/v1/women/businesses/{business_id}/orders` — Business Orders
- `POST` `/v1/women/businesses/{business_id}/pause` — Pause Business
- `POST` `/v1/women/businesses/{business_id}/products` — Add Product
- `DELETE` `/v1/women/businesses/{business_id}/products/{product_id}` — Delete Product
- `PUT` `/v1/women/businesses/{business_id}/products/{product_id}` — Update Product
- `POST` `/v1/women/businesses/{business_id}/resume` — Resume Business
- `GET` `/v1/women/dashboard` — Women Hub Dashboard
- `GET` `/v1/women/garden-crops` — List Garden Crops
- `POST` `/v1/women/garden-crops` — Add Garden Crop
- `DELETE` `/v1/women/garden-crops/{crop_id}` — Delete Garden Crop
- `PUT` `/v1/women/garden-crops/{crop_id}` — Update Garden Crop
- `POST` `/v1/women/garden-crops/{crop_id}/reminders` — Add Crop Reminder
- `POST` `/v1/women/garden-crops/{crop_id}/reminders/{reminder_id}/done` — Complete Crop Reminder
- `POST` `/v1/women/garden-crops/{crop_id}/stage` — Advance Crop Stage
- `POST` `/v1/women/garden-crops/{crop_id}/yield` — Log Crop Yield
- `GET` `/v1/women/garden-plans` — Garden Plans
- `POST` `/v1/women/garden-plans` — Create Garden Plan
- `PUT` `/v1/women/garden-plans/{plan_id}` — Update Garden Plan
- `GET` `/v1/women/garden-templates` — Garden Templates
- `GET` `/v1/women/home-enterprise` — Home Enterprise
- `POST` `/v1/women/home-enterprise` — Create Enterprise Line
- `DELETE` `/v1/women/home-enterprise/expenses/{expense_id}` — Delete Enterprise Expense
- `GET` `/v1/women/home-enterprise/export` — Export Enterprise Ledger
- `GET` `/v1/women/home-enterprise/graph` — Enterprise Profit Graph
- `GET` `/v1/women/home-enterprise/ledger` — Enterprise Ledger
- `POST` `/v1/women/home-enterprise/listings` — Publish Listing
- `POST` `/v1/women/home-enterprise/{line_id}/entries` — Upsert Enterprise Month
- `POST` `/v1/women/home-enterprise/{line_id}/expenses` — Add Enterprise Expense
