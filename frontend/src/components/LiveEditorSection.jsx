import React, { useState } from 'react';
import Editor from '@monaco-editor/react';
import { Play, Sparkles, Trash2, FileCode, CheckCircle2 } from 'lucide-react';

const SAMPLES = {
  python: `import sqlite3
import os

def get_user_data(user_id):
    # Potential SQL Injection vulnerability
    conn = sqlite3.connect("users.db")
    cursor = conn.cursor()
    query = f"SELECT * FROM users WHERE id = '{user_id}'"
    cursor.execute(query)
    return cursor.fetchall()

def run_backup():
    # Command injection risk
    os.system("tar -czf backup.tar.gz /data")
`,
  javascript: `const express = require('express');
const app = express();

app.get('/search', (req, res) => {
  const query = req.query.q;
  // Reflected XSS vulnerability
  res.send('<h1>Search results for: ' + query + '</h1>');
});

function calculateTotal(items) {
  let total = 0;
  for (let i = 0; i < items.length; i++) {
    total += items[i].price;
  }
  return total;
}
`,
  java: `import java.sql.*;

public class UserService {
    public ResultSet findUser(Connection conn, String username) throws SQLException {
        // SQL injection risk
        String sql = "SELECT * FROM accounts WHERE name = '" + username + "'";
        Statement stmt = conn.createStatement();
        return stmt.executeQuery(sql);
    }
}
`,
  typescript: `interface User {
  id: number;
  name: string;
  role: string;
}

const API_TOKEN = "hardcoded-secret-token-123"; // Hardcoded secret risk

export async function fetchUserProfile(userId: string): Promise<any> {
  const response = await fetch(\`/api/users/\${userId}\`, {
    headers: { Authorization: \`Bearer \${API_TOKEN}\` }
  });
  const data = await response.json();
  // Unvalidated dynamic HTML rendering risk
  document.getElementById("profile")!.innerHTML = \`<h2>\${data.name}</h2>\`;
  return data;
}

export function filterAdmins(users: User[]): User[] {
  return users.filter((u) => u.role === "admin");
}
`,
  go: `package main

import (
	"database/sql"
	"fmt"
	"os/exec"
)

func getUser(db *sql.DB, username string) (*sql.Rows, error) {
	// SQL injection risk via string formatting
	query := fmt.Sprintf("SELECT id, email FROM users WHERE username = '%s'", username)
	return db.Query(query)
}

func runHealthCheck(host string) ([]byte, error) {
	// Command injection risk
	cmd := exec.Command("sh", "-c", "ping -c 1 "+host)
	return cmd.Output()
}

func main() {
	fmt.Println("Service initialized")
}
`,
  cpp: `#include <iostream>
#include <cstring>
#include <cstdlib>

void copyUsername(const char* input) {
    char buffer[32];
    // Buffer overflow risk: unbounded strcpy
    strcpy(buffer, input);
    std::cout << "User: " << buffer << std::endl;
}

void runBackup(const char* target) {
    char command[128];
    // Command injection risk
    std::sprintf(command, "tar -czf backup.tar.gz %s", target);
    std::system(command);
}

int main() {
    int* data = new int[10];
    copyUsername("developer");
    // Memory leak: missing delete[] data
    return 0;
}
`,
  c: `#include <stdio.h>
#include <stdlib.h>
#include <string.h>

void greet_user(const char *name) {
    char buf[64];
    // Buffer overflow risk: use snprintf instead
    sprintf(buf, "Welcome, %s!", name);
    printf("%s\\n", buf);
}

char *allocate_record(size_t size) {
    char *ptr = (char *)malloc(size);
    // Missing NULL check after malloc
    strcpy(ptr, "default");
    return ptr;
}

int main(void) {
    char *record = allocate_record(32);
    greet_user(record);
    // Memory leak: missing free(record)
    return 0;
}
`,
  sql: `-- User Accounts & Orders Schema
CREATE TABLE users (
    id INT PRIMARY KEY,
    username VARCHAR(100) NOT NULL,
    password VARCHAR(255) NOT NULL, -- Store salted hashes, never plaintext
    email VARCHAR(255) UNIQUE,
    is_admin BOOLEAN DEFAULT FALSE
);

-- Broad wildcard query without pagination or index hint
SELECT * FROM users WHERE email LIKE '%@example.com%';

-- Potentially destructive update missing strict WHERE condition
UPDATE users SET is_admin = FALSE;

-- Example query with missing parameterization in app layer
SELECT id, username FROM users WHERE username = 'admin' OR '1'='1';
`,
  html: `<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <title>User Login</title>
</head>
<body>
  <div class="login-card">
    <h1>Sign In</h1>
    <!-- Missing CSRF token and autocomplete attributes -->
    <form action="http://example.com/login" method="POST">
      <input type="text" name="username" placeholder="Username" />
      <input type="password" name="password" placeholder="Password" />
      <button type="submit">Login</button>
    </form>
  </div>

  <script>
    const params = new URLSearchParams(window.location.search);
    const msg = params.get('msg');
    // Reflected XSS risk via innerHTML
    if (msg) {
      document.body.innerHTML += '<p>' + msg + '</p>';
    }
  </script>
</body>
</html>
`
};

const DEFAULT_FILENAMES = {
  python: 'main.py',
  javascript: 'server.js',
  typescript: 'app.ts',
  java: 'UserService.java',
  go: 'main.go',
  cpp: 'main.cpp',
  c: 'main.c',
  sql: 'schema.sql',
  html: 'index.html'
};

export default function LiveEditorSection({ onReview, loading }) {
  const [language, setLanguage] = useState('python');
  const [filename, setFilename] = useState(DEFAULT_FILENAMES.python);
  const [code, setCode] = useState(SAMPLES.python);

  const handleLanguageChange = (e) => {
    const lang = e.target.value;
    setLanguage(lang);
    setFilename(DEFAULT_FILENAMES[lang] || `code.${lang}`);
    if (SAMPLES[lang] !== undefined) {
      setCode(SAMPLES[lang]);
    }
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!code.trim()) return;
    onReview({ code, filename, language }, 'paste');
  };

  return (
    <div className="card" style={{ marginBottom: '1.5rem' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem', flexWrap: 'wrap', gap: '0.75rem' }}>
        <div>
          <h2 style={{ fontSize: '1.25rem', fontWeight: 700, color: '#fff', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <FileCode size={20} color="#38bdf8" />
            Live In-Browser Code Editor
          </h2>
          <p style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>
            Type or edit code directly in the browser with full Monaco syntax highlighting and run multi-agent review.
          </p>
        </div>

        <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
          <select
            className="input-field"
            style={{ padding: '0.4rem 0.8rem', fontSize: '0.85rem', width: 'auto' }}
            value={language}
            onChange={handleLanguageChange}
          >
            <option value="python">Python</option>
            <option value="javascript">JavaScript</option>
            <option value="typescript">TypeScript</option>
            <option value="java">Java</option>
            <option value="go">Go</option>
            <option value="cpp">C++</option>
            <option value="c">C</option>
            <option value="sql">SQL</option>
            <option value="html">HTML</option>
          </select>

          <input
            type="text"
            className="input-field"
            style={{ padding: '0.4rem 0.8rem', fontSize: '0.85rem', width: '130px' }}
            value={filename}
            onChange={(e) => setFilename(e.target.value)}
            placeholder="filename"
          />

          <button
            type="button"
            className="btn btn-secondary"
            style={{ padding: '0.4rem 0.8rem', fontSize: '0.85rem' }}
            onClick={() => setCode('')}
            title="Clear Editor"
          >
            <Trash2 size={14} />
          </button>
        </div>
      </div>

      <div style={{ border: '1px solid rgba(255, 255, 255, 0.1)', borderRadius: '8px', overflow: 'hidden', height: '360px', marginBottom: '1rem' }}>
        <Editor
          height="100%"
          language={language}
          theme="vs-dark"
          value={code}
          onChange={(val) => setCode(val || '')}
          options={{
            minimap: { enabled: false },
            fontSize: 14,
            lineNumbers: 'on',
            scrollBeyondLastLine: false,
            automaticLayout: true,
            tabSize: 4
          }}
        />
      </div>

      <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.75rem' }}>
        <button
          type="button"
          className="btn btn-primary"
          onClick={handleSubmit}
          disabled={loading || !code.trim()}
          style={{ minWidth: '180px' }}
        >
          {loading ? (
            <span className="spinner" />
          ) : (
            <>
              <Play size={16} />
              Run Live AI Review
            </>
          )}
        </button>
      </div>
    </div>
  );
}
