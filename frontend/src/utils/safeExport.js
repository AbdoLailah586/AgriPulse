/**
 * CSV & JSON export utilities hardened against Spreadsheet Formula Injection (=, +, -, @, tab, CR).
 */

export function sanitizeCsvCell(value) {
    const str = String(value ?? '');
    const needsPrefix = /^[=+\-@\t\r]/.test(str);
    const safe = needsPrefix ? `'${str}` : str;
    return `"${safe.replace(/"/g, '""')}"`;
}

export function downloadSafeCsv(filename, headers, rows) {
    const headerLine = headers.map(sanitizeCsvCell).join(',');
    const bodyLines = rows.map((row) => row.map(sanitizeCsvCell).join(','));
    const csvContent = '\uFEFF' + [headerLine, ...bodyLines].join('\n');
    const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
}
