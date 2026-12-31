# Feature 1: upload and read the SRS

An SRS is the document that lists what the client wants. This feature saves it and splits it into sections. Later, the AI turns those sections into tasks.

## What happens when you press "Read the document"

```mermaid
sequenceDiagram
  participant B as Browser
  participant A as API
  participant F as Uploads folder
  participant P as PostgreSQL
  participant R as Redis
  participant W as Worker
  B->>A: name, dates and file
  A->>A: check the type, the size and what is inside
  A->>F: save the file under a random name
  A->>P: save the project and document (uploaded)
  A->>R: "read this document"
  A-->>B: saved, in well under a second
  R->>W: next job
  W->>P: status: parsing
  W->>F: open the file
  W->>P: save the sections, status: parsed
  loop every second, until it is read
    B->>A: how is it going?
  end
```

## The parts of a standard upload feature

| Part | What we built | Where |
|---|---|---|
| Page | Drag and drop, a browse button, file name and size, remove, and a sample document | `frontend/src/pages/NewProjectPage.tsx` |
| Form checks | Name, file and both dates are needed. The client date cannot be before the start date | the same page, and `backend/app/api/projects.py` |
| File safety | Type, size and the real content are checked on the backend too | `backend/app/documents/upload.py` |
| Storage | The file goes in a folder, its details go in the database | `save_file` in `upload.py`, and `add_document` in `backend/app/api/documents.py` |
| Background work | A worker reads the file while the page shows the status | `backend/app/jobs.py`, `backend/app/documents/read.py` |
| Reading | Headings, paragraphs and tables become sections with page numbers | `backend/app/reading/` |
| Error messages | Each problem has its own sentence that says what to do | `RejectedFile` in `upload.py`, `UnreadableFile` in `reading/` |
| Permission | Only a manager can upload, and every query filters by organization. See [sign in](sign-in.md) | `backend/app/api/deps.py` |
| Tests | Good, bad, too big, locked, scanned and damaged files | `backend/tests/`, and `*.test.tsx` beside each page |

## Decisions worth explaining

**The page checks the file, and the API checks it again.** The page check is for speed: the person sees the problem at once. The API check is for safety, because anyone can call the API without the page.

**Never trust a file name.** `notes.exe` can be renamed to `notes.pdf`, so the API looks inside the file. A name such as `../../app/main.py` could overwrite code, so the file is saved under a random name and the original is kept only to show on the screen.

**The project and the file arrive in one request.** With two requests, a rejected file would leave an empty project behind.

**The API does not read the document.** A long PDF can take half a minute. The API puts a job in Redis and answers at once, and the worker does the slow part.

**A job may run twice.** If the worker stops in the middle, the queue sends the job again. So reading a finished document does nothing, and the sections are saved in one transaction: all of them or none.

**Two kinds of failure.** A locked or scanned file will fail every time, so the worker stores the reason and stops. A disk or database problem may pass, so the queue tries two more times first.

**No text may disappear silently.** A lost sentence is a lost requirement. Pages that hold only a picture are listed on the screen, a heading with nothing below it keeps its words, and text from Word's "Track changes" is kept.

**Headings are found with rules, not AI.** Word files mark their headings. A PDF only stores letters and positions, so `reading/pdf.py` looks for numbers such as 3.4 and for text that is bigger or bolder. Rules are fast and free, and give the same answer every time.

**Why not Docling, which was in the first plan?** Docling finds headings with AI models. It installs PyTorch and downloads those models, which is heavy for a laptop and a small server. The rules worked on the sample documents we tried, so we start simple. Only `read_file` knows how reading works, so it can be replaced later without touching the rest.

## Limits

- PDF and `.docx`, up to 20 MB and 300 pages.
- Scanned pages are not read.
- A PDF with an unusual layout, such as two columns, can give sections in the wrong order. Open the sections and compare.
- Word files show no page numbers, because their pages depend on the printer and the screen.

## Try it

1. Run `docker compose up --build` and open http://localhost:5173.
2. Press **New project**, then **Use the sample document**. Choose the dates and press **Read the document**.
3. Open **3.4 Topic timer** and find the same sentence in the PDF.
4. Press **Replace file** and choose something wrong, such as a picture or a renamed text file.
5. Stop the worker with `docker compose stop worker`, upload again and watch it wait. Then run `docker compose start worker`.

If a document waits forever, look at `docker compose logs worker`.

## Where the AI part connects

The next feature reads the rows of the `sections` table, in the order of `position`. Each row has the heading path, the pages and the text. A task that stores its `section_id` can always show the sentence it came from. Start it as a second job in `backend/app/jobs.py`, after `read_document` has finished.
