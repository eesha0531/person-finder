# Person Finder Tool

A simple web-based tool that takes a **company name** and **designation** (e.g., CEO, CFO, Founder, CTO) and attempts to find the current person holding that role using free public sources.

Uses **DuckDuckGo** search + page parsing (BeautifulSoup) to extract names from Wikipedia, LinkedIn profiles, company websites, Crunchbase, etc.

**Important note**: Works best for well-known companies with Wikipedia pages or strong LinkedIn presence.  
For small/local businesses (e.g., Khaadi, Lions Sports Travel, boutique travel operators), success rate is lower due to limited public information and scraping restrictions.

## Features

- Input: Company name + Designation (CEO, CFO, CTO, Founder, etc.)
- Searches multiple sources (Wikipedia prioritized, then LinkedIn, company sites, etc.)
- Extracts full name, splits into first/last, shows source URL and confidence score
- Simple HTML + JavaScript frontend
- Flask backend
- No paid APIs required


## Tech Stack

- Backend: Python + Flask
- Search: ddgs (DuckDuckGo free search library)
- Parsing: BeautifulSoup4 + requests
- Frontend: HTML + CSS + vanilla JavaScript (fetch API)

## Setup Instructions

### Prerequisites

- Python 3.8+
- Git

### 1. Clone the repository

```bash
git clone https://github.com/YOUR-USERNAME/person-finder-tool.git
cd person-finder-tool