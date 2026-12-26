# Keystone Health Easy App (Local)

A simple local browser app for Peepaw & Meemaw. No internet needed. Your file stays on your device.

## Open it
- Option 1: Open `app/index.html` in a browser.
- Option 2 (Termux/local server):
  ```sh
  cd app
  python3 -m http.server 8080
  ```
  Then open `http://localhost:8080` in your browser.

## What it does
- Lets you pick a claim JSON file.
- Shows a plain-English summary (amounts, problems found, what to do next).
- Includes a built-in example.

## Safety
- Do not load files containing real SSN/full DOB/medical record numbers into shared environments.
- This is not legal or medical advice.
