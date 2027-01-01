import test from 'node:test';
import assert from 'node:assert/strict';

import {
    ADMIN_DEEP_SEARCH_INDEX,
    filterAdminSearchIndex,
    normalizeAdminQuery,
} from '../src/pages/admin/adminSearchIndex.js';
import { sanitizeCsvCell } from '../src/utils/safeExport.js';
import { isStaleChunkLoadError } from '../src/utils/clientWatchdog.js';

test('normalizeAdminQuery normalizes Arabic hamzas, taa marbouta, alif maqsura, and digits', () => {
    assert.equal(normalizeAdminQuery('إعدادات واتساب ٢'), 'اعدادات واتساب 2');
    assert.equal(normalizeAdminQuery('سياسة الخصوصية أإآى'), 'سياسه الخصوصيه اااي');
});

test('filterAdminSearchIndex respects RBAC visibleSections allowlist', () => {
    const restrictedHits = filterAdminSearchIndex('واتساب', ['overview', 'visitors']);
    assert.equal(restrictedHits.length, 0);

    const allowedHits = filterAdminSearchIndex('واتساب', ['overview', 'whatsapp']);
    assert.ok(allowedHits.some((h) => h.section === 'whatsapp'));
    assert.ok(ADMIN_DEEP_SEARCH_INDEX.length >= 12);
});

test('sanitizeCsvCell prevents CSV formula injection while quoting safely', () => {
    assert.equal(sanitizeCsvCell('=CMD("calc")'), `"'=CMD(""calc"")"`);
    assert.equal(sanitizeCsvCell('+201000000001'), `"'+201000000001"`);
    assert.equal(sanitizeCsvCell('-1+1'), `"'-1+1"`);
    assert.equal(sanitizeCsvCell('@SUM(A1:A2)'), `"'@SUM(A1:A2)"`);
    assert.equal(sanitizeCsvCell('normal_value'), `"normal_value"`);
});

test('isStaleChunkLoadError detects Vite dynamic import chunk failures', () => {
    assert.equal(isStaleChunkLoadError('Failed to fetch dynamically imported module: /assets/Home-abc.js'), true);
    assert.equal(isStaleChunkLoadError('Network request timeout'), false);
});
