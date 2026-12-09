# Justin Paul Andrae Andalleon — Portfolio

A personal portfolio website built with Flask, Jinja templates, HTML, CSS, and JavaScript. It includes an admin area for managing portfolio content and viewing submitted messages.

## Homepage preview

[![Portfolio homepage](static/img/homepage-preview.png)](https://sleepydraee.github.io/portfolio/)

This image is a visual preview; the interactive site runs as a Flask app.

## Run locally

Requires Python 3.10 or later.

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
$env:SECRET_KEY = "replace-with-a-long-random-secret"
$env:ADMIN_USERNAME = "your-admin-username"
$env:ADMIN_PASSWORD = "use-a-strong-unique-password"
python app.py
```

Open [http://127.0.0.1:5000](http://127.0.0.1:5000). The admin sign-in page is at `/admin/login`.

On macOS or Linux, create and activate the virtual environment with `python3 -m venv .venv` and `source .venv/bin/activate`; set the environment variables with `export NAME=value`.

## Configuration

- `SECRET_KEY` — secret used to sign Flask sessions.
- `ADMIN_USERNAME` and `ADMIN_PASSWORD` — optional admin credentials. Set these before the first run for a fresh installation; never use the development fallback password on a public server.
- `GMAIL_ADDRESS` and `GMAIL_APP_PASSWORD` — optional Gmail credentials for forwarding contact messages.

The app stores editable content, admin settings, and its generated secret key under `data/`, and uploaded files under `static/uploads/`. Those runtime files are intentionally excluded from Git. Back them up and use persistent storage if hosting the app.

## Deploying

This repository stores the source code on GitHub. GitHub Pages cannot run this Flask application; to make the app available as a live website, deploy it to a Python web host that supports Flask and persistent storage. Configure the environment variables above on that host and use a production WSGI server such as Gunicorn (`gunicorn app:app`).

## Contact

- [GitHub profile](https://github.com/SleepyDraee)
- [LinkedIn profile](https://www.linkedin.com/in/justin-paul-andrae-andalleon-a14229292)
