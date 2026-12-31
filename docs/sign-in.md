# Feature 2: sign in and roles

Two questions are easy to mix up:

- **Authentication:** who are you? The email and password answer this.
- **Authorization:** what may you do? The role answers this.

## Try it

After `docker compose up --build`, three accounts are ready on your own computer. The password of each is `plansense-local`.

| Email | Role |
|---|---|
| manager@example.com | Manager |
| developer@example.com | Developer |
| tester@example.com | Tester |

Projects from before sign in belong to the manager's company, so they are still there. No email leaves your computer: read them all at http://localhost:8025.

## What happens when you sign in

```mermaid
sequenceDiagram
  participant B as Browser
  participant A as API
  participant R as Redis
  participant P as PostgreSQL
  B->>A: email and password
  A->>R: count this try
  A->>P: find the account
  A->>A: compare the password with the hash
  A->>P: save the hash of a refresh token
  A-->>B: two cookies: access (15 minutes) and refresh (30 days)
  B->>A: show my projects, with the access cookie
  A->>P: read the person's role and company
  A-->>B: only this company's projects
  Note over B,A: 15 minutes later
  B->>A: show my projects
  A-->>B: 401, the access token has ended
  B->>A: renew, with the refresh cookie
  A-->>B: two new cookies
  B->>A: show my projects, again
```

## The parts of a standard sign in feature

Use this list when you ask an AI, or a person, to build a login.

| Part | What we built | Where |
|---|---|---|
| Pages | Create account, sign in, forgot password, new password, join from an invite, sign out | `frontend/src/pages/auth/`, `frontend/src/Bar.tsx` |
| Authentication | The API checks the password and gives a signed JWT for 15 minutes | `backend/app/api/auth.py`, `backend/app/auth/tokens.py` |
| Authorization | Only a manager can create projects, replace files and invite people. The API checks each request | `get_manager` in `backend/app/api/deps.py` |
| Company walls | Every query filters by the company of the signed-in person | `get_current_org_id` in `deps.py` |
| Password safety | Argon2id hash, 15 characters or more, easy ones refused | `backend/app/auth/passwords.py` |
| Session | A refresh token that works once, in a cookie that scripts cannot read | `backend/app/auth/sessions.py` |
| Renewing | The page renews by itself and sends the request again | `frontend/src/api/setup.ts` |
| Protection | Limits on wrong tries, and other websites are refused | `backend/app/auth/limits.py`, `refuse_other_websites` in `deps.py` |
| Error messages | "Email or password is wrong", for both mistakes | `sign_in` in `backend/app/api/auth.py` |
| Page details | Show password, loading state, keyboard use, phone layout | `frontend/src/form.tsx`, `frontend/src/validation.ts` |
| Invites | A manager makes a link that works once, for 7 days | `backend/app/api/team.py`, `frontend/src/pages/TeamPage.tsx` |
| Tests | Right and wrong sign in, expired token, wrong role, another company | `backend/tests/test_auth.py`, `test_permissions.py`, `test_links.py`, and `*.test.tsx` |

## Who can do what

| Action | Manager | Developer or tester |
|---|---|---|
| See the projects and documents of the company | Yes | Yes |
| Create a project, replace its document | Yes | No |
| See the team | Yes | Yes |
| Invite people | Yes | No |

## Decisions worth explaining

**The API decides, not the button.** The page hides "New project" from a developer, but anybody can call the API without the page. So the API refuses too, with 403.

**401 and 403 are different.** 401 means "I do not know who you are". 403 means "I know you, and you may not do this". Another company's project gives 404, so nobody learns that it exists.

**Closed unless opened.** `main.py` puts every route behind sign in, except a short list. One test calls every route without signing in and fails if a new one answers.

**A hash, not encryption.** Encrypted text can be turned back with the key. A hash cannot be turned back at all. Argon2id is slow on purpose, so guessing millions of passwords costs a lot.

**Long passwords, no strange rules.** "One number and one symbol" gives `Password1!`. The American standards office NIST asks for 15 characters when there is no second step, and advises against such rules.

**Two tokens.** The access token is short, so a stolen one is soon useless. The refresh token is long, but works only once. If a used one comes back, somebody copied it, and that whole session ends. A repeat within 10 seconds is allowed, because two browser tabs can renew at the same moment.

**Cookies, not `localStorage`.** Any script on the page can read `localStorage`. An `HttpOnly` cookie is invisible to scripts. But the browser sends cookies by itself, so the API must also refuse requests that come from other websites.

**The role is not in the token.** The token says only who. The role comes from the database each time, so a change counts at once.

**The same answer for everybody.** An unknown email and a wrong password give the same message after the same work. "Forgot password" also always says the same, and a background worker sends the email, so the time shows nothing either.

**Links with a secret.** Reset and invite links work once and expire. The database keeps only a hash of the secret. In the address it comes after `#`, because a browser never sends that part to a server, so it stays out of server logs.

**The example secret cannot reach a real server.** `JWT_SECRET` has a value for local work that everybody can read on GitHub. If `APP_URL` is not on your own computer, the app refuses to start with it, and the three example accounts are not added.

## Test it yourself

1. Open http://localhost:5173. You should land on the sign in page.
2. Press **Sign in** with empty fields. Each field says what is missing.
3. Type a wrong password five times. The sixth try says to wait.
4. Press **Forgot password?**, then open http://localhost:8025 and use the link. This also ends the wait from step 3.
5. As the manager, open **Team**, invite a developer and copy the link.
6. Open the link in a private window and create the account. "New project" is not there.
7. In that window, open http://localhost:8000/docs, choose `POST /api/v1/team/invites`, then **Try it out** and **Execute**. The answer is 403: "Only a manager can do this." You skipped the page, and the API still refused.
8. In the browser's developer tools, open **Application**, then **Cookies**, and delete `access_token`. Refresh the page. You are still signed in, and a new token is there.

## Not included yet

| Left out | Why |
|---|---|
| Checking that a new email is really yours | It needs a real email service, which comes with "Go live". Until then, "Create account" does say when an email already has an account |
| Changing a role, or removing a person | Part of feature 5, People and roles |
| Showing developers only the projects they work on | Projects have no team until feature 5. Today they see every project of their company |
| Limits for each visitor's address on a server | Behind a proxy all visitors look like one. "Go live" must set `FORWARDED_ALLOW_IPS` |
| Sign in with Google, and a code on the phone | Useful, but not needed for version 1 |

One limit to know: signing out ends the session in the database, but a stolen copy of an access token would still work until its 15 minutes are over.
