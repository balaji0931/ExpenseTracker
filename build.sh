#!/usr/bin/env bash
set -o errexit

# Build frontend
cd frontend
npm install
npm run build
cd ..

# Install backend deps
cd backend
pip install -r requirements.txt

# Collect static files (includes React build assets)
python manage.py collectstatic --noinput

# Run migrations
python manage.py migrate --noinput
