#!/usr/bin/env bash
# exit on error
set -o errexit

echo "Building frontend..."
cd frontend
# Install Node.js dependencies
npm install --legacy-peer-deps
# Build the React app
npm run build
cd ..

echo "Building backend..."
cd backend
# Install Python dependencies
pip install -r requirements.txt

# Run migrations
python manage.py migrate

# Collect static files
python manage.py collectstatic --no-input
