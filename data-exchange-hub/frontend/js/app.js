/**
 * 数据交易所聚合平台 - 前端逻辑
 * 优先使用后端API，API不可用时自动降级到本地 data.json + localStorage
 */

// API 基础路径
const API = '';
let USE_LOCAL = false; // 是否降级到本地模式

// 数据存储（本地降级模式使用）
let LOCAL_DB = { datasets: [], platforms: [], contacts: [], data_sources: [], news: [] };
const STORAGE_KEY = 'exchange_hub_edits';

// 当前状态
let currentPage = 1;
let totalPages = 1;
let currentDatasetId = null;
let currentContactId = null;

// ==================== 初始化 ====================
document.addEventListener('DOMContentLoaded', async () => {
    document.querySelectorAll('.nav-link').forEach(link => {
        link.addEventListener('click', (e) => {
            e.preventDefault();
            switchTab(link.dataset.tab);
        });
    });

    // 检测API是否可用
    try {
        const resp = await fetch('/api/stats');
        if (!resp.ok) throw new Error('API not available');
        USE_LOCAL = false;
    } catch (e) {
        console.warn('后端API不可可用，降级到本地数据模式');
        USE_LOCAL = true;
        await loadLocalData();
    }

    loadPlatforms();
    loadStats();
    loadDatasets();
    loadSources();
    loadNews();
});

// ==================== 本地降级模式数据加载 ====================
async function loadLocalData() {
    try {
        const resp = await fetch('data.json');
        if (resp.ok) LOCAL_DB = await resp.json();
    } catch (e) {
        console.error('加载data.json失败', e);
        showToast('提示: 请通过HTTP服务器访问以获得完整功能', 'warning');
    }
    // 恢复localStorage编辑
    try {
        const edits = JSON.parse(localStorage.getItem(STORAGE_KEY) || '{}');
        if (edits.contacts) {
            edits.contacts.forEach(edit => {
                const idx = LOCAL_DB.contacts.findIndex(c => c.id === edit.id);
                if (idx >= 0) LOCAL_DB.contacts[idx] = { ...LOCAL_DB.contacts[idx], ...edit };
                else LOCAL_DB.contacts.push(edit);
            });
        }
        if (edits.newContacts) {
            edits.newContacts.forEach(c => {
                if (!LOCAL_DB.contacts.find(existing => existing.id === c.id)) {
                    LOCAL_DB.contacts.push(c);
                }
            });
        }
    } catch (e) { console.error('恢复编辑失败', e); }
}

// ==================== API 请求 ====================
async function apiGet(url) {
    if (USE_LOCAL) return null;
    try {
        const resp = await fetch(API + url);
        if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
        return await resp.json();
    } catch (e) {
        console.error('API GET error:', e);
        return null;
    }
}

async function apiPost(url, body) {
    if (USE_LOCAL) return null;
    try {
        const resp = await fetch(API + url, {
            method: 'POST', headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(body || {})
        });
        if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
        return await resp.json();
    } catch (e) {
        console.error('API POST error:', e);
        return null;
    }
}

async function apiPut(url, body) {
    if (USE_LOCAL) return null;
    try {
        const resp = await fetch(API + url, {
            method: 'PUT', headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(body || {})
        });
        if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
        return await resp.json();
    } catch (e) {
        console.error('API PUT error:', e);
        return null;
    }
}

async function apiDelete(url) {
    if (USE_LOCAL) return null;
    try {
        const resp = await fetch(API + url, { method: 'DELETE' });
        if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
        return await resp.json();
    } catch (e) {
        console.error('API DELETE error:', e);
        return null;
    }
}

// ==================== Tab 切换 ====================
function switchTab(tabName) {
    document.querySelectorAll('.tab-content').forEach(t => t.classList.remove('active'));
    document.querySelectorAll('.nav-link').forEach(l => l.classList.remove('active'));
    const target = document.getElementById(`tab-${tabName}`);
    if (target) target.classList.add('active');
    const link = document.querySelector(`.nav-link[data-tab="${tabName}"]`);
    if (link) link.classList.add('active');
    // 新增Tab懒加载
    if (tabName === 'compare') loadCompare();
    else if (tabName === 'demands') loadDemands();
    else if (tabName === 'ratings') loadRatings();
    else if (tabName === 'api-keys') loadApiKeys();
    else if (tabName === 'schedule') loadSchedule();
}

// ==================== 统计数据 ====================
async function loadStats() {
    if (USE_LOCAL) {
        loadStatsLocal();
        return;
    }
    const data = await apiGet('/api/stats');
    if (!data) return;

    document.getElementById('stat-total-datasets').textContent = data.total_datasets;
    document.getElementById('stat-total-platforms').textContent = data.total_platforms;
    document.getElementById('stat-unverified').textContent = data.unverified_datasets;
    document.getElementById('stat-unknown-contacts').textContent = data.unknown_contacts;
    document.getElementById('stat-verified-contacts').textContent = data.verified_contacts;
    document.getElementById('stat-news').textContent = data.total_news;

    renderBarChart('platform-chart', data.platform_stats, 'platform_code', 'cnt');
    renderBarChart('category-chart', data.category_stats, 'category', 'cnt');
    renderBarChart('provider-chart', data.provider_stats, 'provider', 'cnt');

    document.getElementById('verification-overview').innerHTML = `
        <div class="verify-item verify-success"><span class="verify-item-label">已验证数据集</span><span class="verify-item-count">${data.verified_datasets}</span></div>
        <div class="verify-item verify-warning"><span class="verify-item-label">待验证数据集</span><span class="verify-item-count">${data.unverified_datasets}</span></div>
        <div class="verify-item verify-danger"><span class="verify-item-label">未知联系方式</span><span class="verify-item-count">${data.unknown_contacts}</span></div>
        <div class="verify-item verify-success"><span class="verify-item-label">已验证联系方式</span><span class="verify-item-count">${data.verified_contacts}</span></div>
    `;
}

function loadStatsLocal() {
    const data = {
        total_datasets: LOCAL_DB.datasets.length,
        total_platforms: LOCAL_DB.platforms.length,
        verified: LOCAL_DB.datasets.filter(d => d.verification_status === 'verified').length,
        unverified: LOCAL_DB.datasets.filter(d => d.verification_status === 'unverified').length,
        unknown_contacts: LOCAL_DB.contacts.filter(c => c.verification_status === 'unknown').length,
        verified_contacts: LOCAL_DB.contacts.filter(c => c.verification_status === 'verified').length,
        total_news: LOCAL_DB.news.length,
    };
    document.getElementById('stat-total-datasets').textContent = data.total_datasets;
    document.getElementById('stat-total-platforms').textContent = data.total_platforms;
    document.getElementById('stat-unverified').textContent = data.unverified;
    document.getElementById('stat-unknown-contacts').textContent = data.unknown_contacts;
    document.getElementById('stat-verified-contacts').textContent = data.verified_contacts;
    document.getElementById('stat-news').textContent = data.total_news;

    const pStats = [];
    LOCAL_DB.platforms.forEach(p => {
        const cnt = LOCAL_DB.datasets.filter(d => d.platform_code === p.code).length;
        if (cnt > 0) pStats.push({ platform_code: p.code, cnt });
    });
    const cMap = {};
    LOCAL_DB.datasets.forEach(d => { const c = d.category || '未分类'; cMap[c] = (cMap[c] || 0) + 1; });
    const cStats = Object.entries(cMap).map(([category, cnt]) => ({ category, cnt }));
    const provMap = {};
    LOCAL_DB.datasets.forEach(d => { const p = d.provider || '未知'; provMap[p] = (provMap[p] || 0) + 1; });
    const provStats = Object.entries(provMap).map(([provider, cnt]) => ({ provider, cnt }));

    renderBarChart('platform-chart', pStats, 'platform_code', 'cnt');
    renderBarChart('category-chart', cStats, 'category', 'cnt');
    renderBarChart('provider-chart', provStats, 'provider', 'cnt');

    document.getElementById('verification-overview').innerHTML = `
        <div class="verify-item verify-success"><span class="verify-item-label">已验证数据集</span><span class="verify-item-count">${data.verified}</span></div>
        <div class="verify-item verify-warning"><span class="verify-item-label">待验证数据集</span><span class="verify-item-count">${data.unverified}</span></div>
        <div class="verify-item verify-danger"><span class="verify-item-label">未知联系方式</span><span class="verify-item-count">${data.unknown_contacts}</span></div>
        <div class="verify-item verify-success"><span class="verify-item-label">已验证联系方式</span><span class="verify-item-count">${data.verified_contacts}</span></div>
    `;
}

function renderBarChart(containerId, data, labelKey, valueKey) {
    const container = document.getElementById(containerId);
    if (!data || data.length === 0) { container.innerHTML = '<div class="loading">暂无数据</div>'; return; }
    const maxVal = Math.max(...data.map(d => d[valueKey]));
    const colors = ['', 'color-2', 'color-3', 'color-4'];
    container.innerHTML = data.map((item, i) => {
        const percent = maxVal > 0 ? (item[valueKey] / maxVal * 100) : 0;
        return `<div class="chart-bar-item"><div class="chart-bar-label"><span>${escapeHtml(item[labelKey] || '未知')}</span><span>${item[valueKey]}</span></div><div class="chart-bar"><div class="chart-bar-fill ${colors[i % colors.length]}" style="width:${percent}%"></div></div></div>`;
    }).join('');
}

// ==================== 平台列表 ====================
async function loadPlatforms() {
    if (USE_LOCAL) {
        const select = document.getElementById('filter-platform');
        select.innerHTML = '<option value="">全部平台</option>';
        LOCAL_DB.platforms.forEach(p => {
            const count = LOCAL_DB.datasets.filter(d => d.platform_code === p.code).length;
            const opt = document.createElement('option');
            opt.value = p.code; opt.textContent = `${p.name} (${count})`;
            select.appendChild(opt);
        });
        return;
    }
    const data = await apiGet('/api/platforms');
    if (!data) return;
    const select = document.getElementById('filter-platform');
    select.innerHTML = '<option value="">全部平台</option>';
    data.forEach(p => {
        const opt = document.createElement('option');
        opt.value = p.code; opt.textContent = `${p.name} (${p.dataset_count})`;
        select.appendChild(opt);
    });
}

// ==================== 数据集列表 ====================
let searchTimer = null;
function debouncedSearch() {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(() => { currentPage = 1; loadDatasets(); }, 300);
}

async function loadDatasets() {
    const keyword = document.getElementById('search-keyword').value;
    const platform = document.getElementById('filter-platform').value;
    const category = document.getElementById('filter-category').value;
    const verification = document.getElementById('filter-verification').value;
    const provider = (document.getElementById('filter-provider') || {}).value || '';
    const region = (document.getElementById('filter-region') || {}).value || '';
    const dataType = (document.getElementById('filter-data-type') || {}).value || '';
    const priceMin = (document.getElementById('filter-price-min') || {}).value || '';
    const priceMax = (document.getElementById('filter-price-max') || {}).value || '';

    if (USE_LOCAL) {
        loadDatasetsLocal(keyword, platform, category, verification, provider, region, dataType, priceMin, priceMax);
        return;
    }

    const params = new URLSearchParams({ page: currentPage, page_size: 20 });
    if (keyword) params.set('keyword', keyword);
    if (platform) params.set('platform', platform);
    if (category) params.set('category', category);
    if (verification) params.set('verification_status', verification);
    if (provider) params.set('provider', provider);
    if (region) params.set('region', region);
    if (dataType) params.set('data_type', dataType);
    if (priceMin) params.set('min_price', priceMin);
    if (priceMax) params.set('max_price', priceMax);

    const data = await apiGet(`/api/search?${params}`);
    if (!data) return;

    document.getElementById('result-count').textContent = `共 ${data.total} 条`;
    totalPages = Math.ceil(data.total / data.page_size);
    renderDatasetTable(data.data);
    renderPagination();
}

function loadDatasetsLocal(keyword, platform, category, verification, provider, region, dataType, priceMin, priceMax) {
    // 解析价格为数字用于区间比较
    const parsePrice = (p) => {
        if (!p) return null;
        const n = parseFloat(String(p).replace(/[^\d.]/g, ''));
        return isNaN(n) ? null : n;
    };
    const minNum = priceMin ? parseFloat(priceMin) : null;
    const maxNum = priceMax ? parseFloat(priceMax) : null;

    let filtered = LOCAL_DB.datasets.filter(ds => {
        if (platform && ds.platform_code !== platform) return false;
        if (category && ds.category !== category) return false;
        if (verification && ds.verification_status !== verification) return false;
        if (provider) {
            const pText = (ds.provider || '').toLowerCase();
            if (!pText.includes(provider.toLowerCase())) return false;
        }
        if (region && ds.region && ds.region !== region) return false;
        if (dataType && ds.data_type && ds.data_type !== dataType) return false;
        if (minNum !== null || maxNum !== null) {
            const priceNum = parsePrice(ds.price);
            if (priceNum === null) return false;
            if (minNum !== null && priceNum < minNum) return false;
            if (maxNum !== null && priceNum > maxNum) return false;
        }
        if (keyword) {
            const text = (ds.name + ' ' + (ds.description || '')).toLowerCase();
            if (!text.includes(keyword.toLowerCase())) return false;
        }
        return true;
    });
    const pageSize = 20;
    totalPages = Math.ceil(filtered.length / pageSize) || 1;
    const offset = (currentPage - 1) * pageSize;
    document.getElementById('result-count').textContent = `共 ${filtered.length} 条`;
    renderDatasetTable(filtered.slice(offset, offset + pageSize));
    renderPagination();
}

function renderDatasetTable(datasets) {
    const tbody = document.getElementById('dataset-tbody');
    if (!datasets || datasets.length === 0) {
        tbody.innerHTML = '<tr><td colspan="11" class="loading">暂无数据</td></tr>';
        return;
    }

    tbody.innerHTML = datasets.map(ds => {
        let contact = null;
        if (ds.contacts && ds.contacts.length > 0) {
            contact = ds.contacts[0];
        } else if (USE_LOCAL) {
            const cs = LOCAL_DB.contacts.filter(c => c.dataset_id === ds.id);
            if (cs.length > 0) contact = cs[0];
        }
        const phoneDisplay = contact && contact.phone
            ? `<span class="contact-phone">${escapeHtml(contact.phone)}</span>`
            : '<span style="color:var(--gray-400)">-</span>';
        const contactBadge = contact ? verificationBadge(contact.verification_status) : '<span class="badge badge-danger">未知</span>';

        return `<tr>
            <td><div class="dataset-name" title="${escapeHtml(ds.name)}">${escapeHtml(ds.name)}</div><div class="dataset-desc" title="${escapeHtml(ds.description || '')}">${escapeHtml(ds.description || '')}</div></td>
            <td>${escapeHtml(ds.provider || '-')}</td>
            <td><span class="badge badge-info">${escapeHtml(ds.platform_code)}</span></td>
            <td>${escapeHtml(ds.category || '-')}</td>
            <td>${escapeHtml(ds.price || '-')}</td>
            <td>${escapeHtml(ds.quality_score || '-')}</td>
            <td>${phoneDisplay}<div style="margin-top:4px">${contactBadge}</div></td>
            <td>${escapeHtml(ds.source_type || '来源')}</td>
            <td>${escapeHtml(ds.published_date || '-')}</td>
            <td>${verificationBadge(ds.verification_status)}</td>
            <td><div style="display:flex;gap:4px;flex-wrap:wrap"><button class="btn btn-sm btn-outline" onclick="showDatasetDetail(${ds.id})">详情</button><button class="btn btn-sm btn-outline" onclick="editContact(${ds.id})">编辑联系</button></div></td>
        </tr>`;
    }).join('');
}

function verificationBadge(status) {
    const map = {
        'verified': '<span class="badge badge-success">已验证</span>',
        'unverified': '<span class="badge badge-warning">待验证</span>',
        'unknown': '<span class="badge badge-danger">未知</span>',
    };
    return map[status] || `<span class="badge badge-warning">${escapeHtml(status)}</span>`;
}

function renderPagination() {
    const container = document.getElementById('pagination');
    if (totalPages <= 1) { container.innerHTML = ''; return; }
    let html = `<button class="page-btn" ${currentPage <= 1 ? 'disabled' : ''} onclick="goToPage(${currentPage - 1})">上一页</button>`;
    const start = Math.max(1, currentPage - 2);
    const end = Math.min(totalPages, currentPage + 2);
    for (let i = start; i <= end; i++) html += `<button class="page-btn ${i === currentPage ? 'active' : ''}" onclick="goToPage(${i})">${i}</button>`;
    html += `<button class="page-btn" ${currentPage >= totalPages ? 'disabled' : ''} onclick="goToPage(${currentPage + 1})">下一页</button>`;
    container.innerHTML = html;
}

function goToPage(page) { currentPage = page; loadDatasets(); }

// ==================== 数据集详情 ====================
async function showDatasetDetail(id) {
    let ds;
    if (USE_LOCAL) {
        ds = LOCAL_DB.datasets.find(d => d.id === id);
        if (ds) {
            ds = { ...ds,
                contacts: LOCAL_DB.contacts.filter(c => c.dataset_id === id),
                data_sources: LOCAL_DB.data_sources.filter(s => s.dataset_id === id),
            };
        }
    } else {
        ds = await apiGet(`/api/datasets/${id}`);
    }
    if (!ds) { showToast('加载失败', 'error'); return; }

    document.getElementById('modal-title').textContent = ds.name;

    let contactsHtml = ds.contacts && ds.contacts.length > 0 ? ds.contacts.map(c => `
        <div class="contact-card">
            <div class="contact-card-row">
                <div>
                    <div class="contact-card-phone">${c.phone ? escapeHtml(c.phone) : '<span style="color:var(--gray-400)">未填写电话</span>'}</div>
                    <div class="contact-card-meta">${c.phone_type || '商务电话'} | ${verificationBadge(c.verification_status)}</div>
                </div>
                <button class="btn btn-sm btn-outline" onclick="editContact(${ds.id}, ${c.id})">编辑</button>
            </div>
            ${c.verification_note ? `<div class="contact-card-meta" style="margin-top:8px">备注: ${escapeHtml(c.verification_note)}</div>` : ''}
            ${c.source ? `<div class="contact-card-meta">来源: ${escapeHtml(c.source)}</div>` : ''}
            ${c.search_clues ? `<div class="contact-card-clues">查找线索: ${escapeHtml(c.search_clues)}</div>` : ''}
        </div>`).join('') : '<div class="loading">暂无联系方式记录</div>';

    let sourcesHtml = ds.data_sources && ds.data_sources.length > 0 ? ds.data_sources.map(s => `
        <div class="contact-card">
            <div class="contact-card-row"><strong>${escapeHtml(s.source_name || '未命名')}</strong>${verificationBadge(s.verification_status)}</div>
            ${s.source_url ? `<div class="contact-card-meta">URL: <a href="${escapeHtml(s.source_url)}" target="_blank">${escapeHtml(s.source_url)}</a></div>` : ''}
            ${s.source_type ? `<div class="contact-card-meta">类型: ${escapeHtml(s.source_type)}</div>` : ''}
            ${s.access_method ? `<div class="contact-card-meta">访问方式: ${escapeHtml(s.access_method)}</div>` : ''}
            ${s.description ? `<div class="contact-card-meta">描述: ${escapeHtml(s.description)}</div>` : ''}
        </div>`).join('') : '<div class="loading">暂无数据源信息</div>';

    document.getElementById('modal-body').innerHTML = `
        <div class="detail-section">
            <h4>基本信息</h4>
            <div class="detail-row"><div class="detail-label">数据集名称</div><div class="detail-value">${escapeHtml(ds.name)}</div></div>
            <div class="detail-row"><div class="detail-label">描述</div><div class="detail-value">${escapeHtml(ds.description || '-')}</div></div>
            <div class="detail-row"><div class="detail-label">提供方</div><div class="detail-value">${escapeHtml(ds.provider || '-')}</div></div>
            <div class="detail-row"><div class="detail-label">交易所</div><div class="detail-value"><span class="badge badge-info">${escapeHtml(ds.platform_code)}</span></div></div>
            <div class="detail-row"><div class="detail-label">分类</div><div class="detail-value">${escapeHtml(ds.category || '-')}</div></div>
            <div class="detail-row"><div class="detail-label">价格</div><div class="detail-value">${escapeHtml(ds.price || '-')}</div></div>
            <div class="detail-row"><div class="detail-label">数据量</div><div class="detail-value">${escapeHtml(ds.data_volume || '-')}</div></div>
            <div class="detail-row"><div class="detail-label">质量评分</div><div class="detail-value">${escapeHtml(ds.quality_score || '-')}</div></div>
            <div class="detail-row"><div class="detail-label">来源类型</div><div class="detail-value">${escapeHtml(ds.source_type || '-')}</div></div>
            <div class="detail-row"><div class="detail-label">发布日期</div><div class="detail-value">${escapeHtml(ds.published_date || '-')}</div></div>
            <div class="detail-row"><div class="detail-label">验证状态</div><div class="detail-value">${verificationBadge(ds.verification_status)}</div></div>
            <div class="detail-row"><div class="detail-label">验证备注</div><div class="detail-value">${escapeHtml(ds.verification_note || '-')}</div></div>
            ${ds.source_url ? `<div class="detail-row"><div class="detail-label">来源URL</div><div class="detail-value"><a href="${escapeHtml(ds.source_url)}" target="_blank">${escapeHtml(ds.source_url)}</a></div></div>` : ''}
        </div>
        <div class="detail-section">
            <h4>联系方式（可编辑）</h4>
            ${contactsHtml}
            <button class="btn btn-sm btn-outline" onclick="editContact(${ds.id})" style="margin-top:8px">+ 添加联系方式</button>
        </div>
        <div class="detail-section">
            <h4>数据源定位</h4>
            ${sourcesHtml}
        </div>`;
    openModal('dataset-modal');
}

// ==================== 联系方式编辑 ====================
async function editContact(datasetId, contactId) {
    currentDatasetId = datasetId;
    currentContactId = contactId || null;

    let ds;
    if (USE_LOCAL) {
        ds = LOCAL_DB.datasets.find(d => d.id === datasetId);
    } else {
        ds = await apiGet(`/api/datasets/${datasetId}`);
    }
    if (!ds) return;

    document.getElementById('contact-dataset-name').value = ds.name;
    document.getElementById('contact-provider').value = ds.provider || '';

    let contact = null;
    if (contactId) {
        if (USE_LOCAL) {
            contact = LOCAL_DB.contacts.find(c => c.id === contactId);
        } else {
            contact = ds.contacts ? ds.contacts.find(c => c.id === contactId) : null;
        }
    }

    document.getElementById('contact-phone').value = contact?.phone || '';
    document.getElementById('contact-phone-type').value = contact?.phone_type || 'business';
    document.getElementById('contact-verification').value = contact?.verification_status || 'unverified';
    document.getElementById('contact-source').value = contact?.source || '';
    document.getElementById('contact-note').value = contact?.verification_note || '';
    document.getElementById('contact-clues').value = contact?.search_clues || '';

    closeModal('dataset-modal');
    openModal('contact-modal');
}

async function saveContact() {
    const phone = document.getElementById('contact-phone').value.trim();
    const phoneType = document.getElementById('contact-phone-type').value;
    const verification = document.getElementById('contact-verification').value;
    const source = document.getElementById('contact-source').value.trim();
    const note = document.getElementById('contact-note').value.trim();
    const clues = document.getElementById('contact-clues').value.trim();

    const body = {
        phone: phone || null, phone_type: phoneType,
        verification_status: verification, verification_note: note || null,
        source: source || null, search_clues: clues || null,
    };

    if (USE_LOCAL) {
        // 本地模式 - 保存到 localStorage
        if (currentContactId) {
            const idx = LOCAL_DB.contacts.findIndex(c => c.id === currentContactId);
            if (idx >= 0) LOCAL_DB.contacts[idx] = { ...LOCAL_DB.contacts[idx], ...body, _edited: true };
        } else {
            const newId = Math.max(0, ...LOCAL_DB.contacts.map(c => c.id)) + 1;
            const ds = LOCAL_DB.datasets.find(d => d.id === currentDatasetId);
            LOCAL_DB.contacts.push({ id: newId, dataset_id: currentDatasetId, provider: ds?.provider || '', ...body, _new: true, _edited: true });
        }
        const edits = {
            contacts: LOCAL_DB.contacts.filter(c => c._edited && !c._new),
            newContacts: LOCAL_DB.contacts.filter(c => c._new),
        };
        localStorage.setItem(STORAGE_KEY, JSON.stringify(edits));
        showToast('联系方式已保存到本地浏览器', 'success');
    } else {
        // API模式
        let result;
        if (currentContactId) result = await apiPut(`/api/contacts/${currentContactId}`, body);
        else result = await apiPost(`/api/datasets/${currentDatasetId}/contacts`, body);
        if (result && result.success) showToast('联系方式保存成功', 'success');
        else { showToast('保存失败，请重试', 'error'); return; }
    }

    closeModal('contact-modal');
    loadDatasets();
    loadStats();
}

// ==================== 数据源定位 ====================
async function loadSources() {
    let datasets;
    if (USE_LOCAL) {
        datasets = LOCAL_DB.datasets;
    } else {
        const data = await apiGet('/api/datasets?page_size=100');
        if (!data || !data.data) return;
        datasets = data.data;
    }

    const grid = document.getElementById('sources-grid');
    grid.innerHTML = datasets.map(ds => {
        let source = null;
        if (USE_LOCAL) {
            source = LOCAL_DB.data_sources.find(s => s.dataset_id === ds.id);
        } else {
            source = ds.data_sources && ds.data_sources.length > 0 ? ds.data_sources[0] : null;
        }
        const verifyClass = source ? source.verification_status : 'unverified';
        return `<div class="source-card ${verifyClass}">
            <h4>${escapeHtml(ds.name)}</h4>
            <div class="source-meta">
                <span class="badge badge-info">${escapeHtml(ds.platform_code)}</span>
                <span class="badge badge-warning">${escapeHtml(ds.category || '未分类')}</span>
                ${verificationBadge(ds.verification_status)}
            </div>
            <div class="source-info-row"><span class="source-info-label">数据源</span><span class="source-info-value">${source ? escapeHtml(source.source_name || '-') : '待定位'}</span></div>
            <div class="source-info-row"><span class="source-info-label">URL</span><span class="source-info-value">${source && source.source_url ? `<a href="${escapeHtml(source.source_url)}" target="_blank">${escapeHtml(source.source_url)}</a>` : '待核实'}</span></div>
            <div class="source-info-row"><span class="source-info-label">类型</span><span class="source-info-value">${source ? escapeHtml(source.source_type || '-') : '-'}</span></div>
            <div class="source-info-row"><span class="source-info-label">访问方式</span><span class="source-info-value">${source ? escapeHtml(source.access_method || '-') : '-'}</span></div>
            <div class="source-info-row"><span class="source-info-label">提供方</span><span class="source-info-value">${escapeHtml(ds.provider || '-')}</span></div>
            <div class="source-actions">
                <button class="btn btn-sm btn-outline" onclick="showDatasetDetail(${ds.id})">查看详情</button>
                <button class="btn btn-sm btn-outline" onclick="editContact(${ds.id})">编辑联系</button>
            </div>
        </div>`;
    }).join('');
}

// ==================== 资讯 ====================
async function loadNews() {
    const container = document.getElementById('news-list');

    if (USE_LOCAL) {
        if (!LOCAL_DB.news || LOCAL_DB.news.length === 0) {
            container.innerHTML = `<div class="loading">暂无资讯数据。启动后端服务器后点击「刷新资讯」可从公开来源获取。<br><br><strong>资讯来源说明：</strong>所有资讯均来自公开来源，标注来源名称、链接和发布时间，不编造任何信息。</div>`;
            return;
        }
        renderNews(LOCAL_DB.news);
        return;
    }

    const data = await apiGet('/api/news?limit=50');
    if (!data || data.length === 0) {
        container.innerHTML = `<div class="loading">暂无资讯。点击「刷新资讯」从公开来源获取最新内容。</div>`;
        return;
    }
    renderNews(data);
}

function renderNews(items) {
    document.getElementById('news-list').innerHTML = items.map(item => `
        <div class="news-item">
            <div class="news-item-title">${escapeHtml(item.title)}</div>
            ${item.summary ? `<div class="news-item-summary">${escapeHtml(item.summary)}</div>` : ''}
            <div class="news-item-meta">
                <span class="news-source-tag">${escapeHtml(item.source_name)}</span>
                <span>📅 ${escapeHtml(item.published_at || '未知日期')}</span>
                <span>🌐 ${escapeHtml(item.region || '全球')}</span>
                <span>📂 ${escapeHtml(item.category || '综合')}</span>
                ${item.source_url ? `<a href="${escapeHtml(item.source_url)}" target="_blank">查看原文 →</a>` : ''}
            </div>
        </div>`).join('');
}

async function refreshNews() {
    if (USE_LOCAL) { showToast('资讯刷新需要后端服务器支持', 'warning'); return; }
    showToast('正在刷新资讯...', 'info');
    const result = await apiPost('/api/news/refresh');
    if (result) {
        showToast(`获取${result.total_fetched}条，新增${result.saved}条`, 'success');
        loadNews(); loadStats();
    } else showToast('刷新失败，部分资讯源可能不可访问', 'error');
}

// ==================== 采集 ====================
function showScrapeModal() {
    document.getElementById('scrape-result').innerHTML = '';
    openModal('scrape-modal');
}

async function executeScrape() {
    const platform = document.getElementById('scrape-platform').value;
    const keyword = document.getElementById('scrape-keyword').value.trim();
    const btn = document.getElementById('scrape-btn');

    if (USE_LOCAL) {
        document.getElementById('scrape-result').innerHTML = '<div class="scrape-result-item error">采集功能需要后端服务器支持。请运行 python server.py 后使用。</div>';
        return;
    }

    btn.disabled = true; btn.textContent = '采集中...';
    document.getElementById('scrape-result').innerHTML = '<div class="loading">正在从平台获取数据，请稍候...</div>';

    const params = keyword ? `?keyword=${encodeURIComponent(keyword)}` : '';
    const result = await apiPost(`/api/scrape/${platform}${params}`);

    btn.disabled = false; btn.textContent = '开始采集';

    const container = document.getElementById('scrape-result');
    if (!result) { container.innerHTML = '<div class="scrape-result-item error">采集请求失败</div>'; return; }
    if (result.results) {
        container.innerHTML = result.results.map(r => `<div class="scrape-result-item ${r.success ? 'success' : 'error'}">${escapeHtml(r.message || JSON.stringify(r))}</div>`).join('');
    } else {
        container.innerHTML = `<div class="scrape-result-item ${result.success ? 'success' : 'error'}">${escapeHtml(result.message || JSON.stringify(result))}</div>`;
    }

    if (result.success || (result.results && result.results.some(r => r.saved > 0))) {
        loadDatasets(); loadStats(); loadSources();
        showToast('采集完成，数据已更新', 'success');
    }
}

// ==================== 导出 ====================
function exportCSV() {
    const keyword = document.getElementById('search-keyword').value.toLowerCase();
    const platform = document.getElementById('filter-platform').value;
    const category = document.getElementById('filter-category').value;

    let filtered;
    if (USE_LOCAL) {
        filtered = LOCAL_DB.datasets.filter(ds => {
            if (platform && ds.platform_code !== platform) return false;
            if (category && ds.category !== category) return false;
            if (keyword) { const text = (ds.name + ' ' + (ds.description || '')).toLowerCase(); if (!text.includes(keyword)) return false; }
            return true;
        });
    } else {
        const params = new URLSearchParams();
        if (platform) params.set('platform', platform);
        if (category) params.set('category', category);
        window.open(`/api/export/csv?${params}`, '_blank');
        showToast('CSV导出已开始下载', 'success');
        return;
    }

    const headers = ["ID", "名称", "描述", "提供方", "平台代码", "分类", "价格", "数据量", "质量评分", "来源URL", "来源类型", "发布日期", "验证状态", "验证备注", "创建时间"];
    let csv = headers.join(',') + '\n';
    filtered.forEach(r => {
        csv += [r.id, r.name, r.description, r.provider, r.platform_code, r.category, r.price, r.data_volume, r.quality_score, r.source_url, r.source_type, r.published_date, r.verification_status, r.verification_note, r.created_at]
            .map(cell => `"${String(cell || '').replace(/"/g, '""')}"`).join(',') + '\n';
    });

    const blob = new Blob(['\ufeff' + csv], { type: 'text/csv;charset=utf-8;' });
    const link = document.createElement('a');
    link.href = URL.createObjectURL(blob);
    link.download = `datasets_${new Date().toISOString().slice(0, 10)}.csv`;
    link.click();
    showToast(`已导出 ${filtered.length} 条数据`, 'success');
}

// ==================== 弹窗控制 ====================
function openModal(id) { document.getElementById(id).classList.add('active'); }
function closeModal(id) { document.getElementById(id).classList.remove('active'); }

document.addEventListener('click', (e) => {
    if (e.target.classList.contains('modal-overlay')) e.target.closest('.modal').classList.remove('active');
});
document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') document.querySelectorAll('.modal.active').forEach(m => m.classList.remove('active'));
});

// ==================== Toast ====================
function showToast(message, type = 'info') {
    const container = document.getElementById('toast-container');
    if (!container) return;
    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    const iconMap = {
        success: '✓',
        error: '✕',
        warning: '⚠',
        info: 'ℹ'
    };
    const icon = iconMap[type] || 'ℹ';
    toast.innerHTML = `<span style="font-weight:700;font-size:15px">${icon}</span><span>${escapeHtml(message)}</span>`;
    container.appendChild(toast);
    setTimeout(() => {
        toast.style.opacity = '0';
        toast.style.transform = 'translateX(100%) scale(0.9)';
        toast.style.transition = 'all 0.25s cubic-bezier(0.16, 1, 0.3, 1)';
        setTimeout(() => toast.remove(), 250);
    }, 3200);
}

// ==================== 工具 ====================
function escapeHtml(str) {
    if (str === null || str === undefined) return '';
    return String(str).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#039;');
}

// ==================== 本地存储辅助 ====================
const DEMANDS_STORAGE = 'exchange_hub_demands';
const RATINGS_STORAGE = 'exchange_hub_ratings';
const APIKEYS_STORAGE = 'exchange_hub_apikeys';
const SCHEDULE_STORAGE = 'exchange_hub_schedule';

function getLocalList(key) {
    try { return JSON.parse(localStorage.getItem(key) || '[]'); }
    catch (e) { return []; }
}
function setLocalList(key, list) {
    localStorage.setItem(key, JSON.stringify(list));
}
function maskApiKey(key) {
    if (!key) return '-';
    const s = String(key);
    if (s.length <= 8) return '****' + s.slice(-4);
    return s.slice(0, 4) + '****' + s.slice(-4);
}
function renderStars(score) {
    const n = Math.round(score || 0);
    let html = '';
    for (let i = 1; i <= 5; i++) {
        html += i <= n ? '★' : `<span class="star-empty">★</span>`;
    }
    return `<span class="stars">${html}</span>`;
}

// ==================== 数据对比 ====================
async function loadCompare() {
    const category = document.getElementById('compare-category').value;
    const provider = document.getElementById('compare-provider').value.trim();
    const tbody = document.getElementById('compare-tbody');

    if (!category) {
        tbody.innerHTML = '<tr><td colspan="8" class="loading">请选择分类后点击「查询对比」</td></tr>';
        return;
    }

    tbody.innerHTML = '<tr><td colspan="8" class="loading">加载中...</td></tr>';

    let items = [];
    if (USE_LOCAL) {
        items = LOCAL_DB.datasets.filter(ds => {
            if (ds.category !== category) return false;
            if (provider && !(ds.provider || '').toLowerCase().includes(provider.toLowerCase())) return false;
            return true;
        });
        if (!items || items.length === 0) {
            tbody.innerHTML = '<tr><td colspan="8" class="loading">暂无对比数据</td></tr>';
            return;
        }
        tbody.innerHTML = items.map(ds => `<tr>
            <td><div class="dataset-name" title="${escapeHtml(ds.name)}">${escapeHtml(ds.name)}</div></td>
            <td>${escapeHtml(ds.provider || '-')}</td>
            <td><span class="badge badge-info">${escapeHtml(ds.platform_code || '-')}</span></td>
            <td>${escapeHtml(ds.category || '-')}</td>
            <td>${escapeHtml(ds.price || '-')}</td>
            <td>${escapeHtml(ds.data_volume || '-')}</td>
            <td>${escapeHtml(ds.quality_score || '-')}</td>
            <td>${escapeHtml(ds.region || '-')}</td>
        </tr>`).join('');
        return;
    }

    // API模式：返回按平台分组的统计
    const params = new URLSearchParams({ category });
    if (provider) params.set('provider', provider);
    const data = await apiGet(`/api/compare?${params}`);
    if (data === null) { showToast('加载对比数据失败', 'error'); tbody.innerHTML = '<tr><td colspan="8" class="loading">加载失败</td></tr>'; return; }

    const platforms = data.platforms || [];
    if (platforms.length === 0) {
        tbody.innerHTML = '<tr><td colspan="8" class="loading">暂无对比数据</td></tr>';
        return;
    }

    // 渲染：先平台统计行，再该平台下各数据集行
    let html = '';
    for (const p of platforms) {
        html += `<tr style="background:var(--gray-50);font-weight:600">
            <td colspan="2"><span class="badge badge-info">${escapeHtml(p.platform_name)}</span></td>
            <td>${p.dataset_count}条</td>
            <td>-</td>
            <td>最低:${p.min_price ?? '-'} | 最高:${p.max_price ?? '-'} | 均价:${p.avg_price ?? '-'}</td>
            <td colspan="3">-</td>
        </tr>`;
        if (p.datasets) {
            for (const ds of p.datasets) {
                html += `<tr>
                    <td><div class="dataset-name" title="${escapeHtml(ds.name)}">${escapeHtml(ds.name)}</div></td>
                    <td>${escapeHtml(ds.provider || '-')}</td>
                    <td>${escapeHtml(p.platform_name)}</td>
                    <td>${escapeHtml(ds.category || '-')}</td>
                    <td>${escapeHtml(ds.price || '-')}${ds.price_value != null ? ' (' + ds.price_value + ')' : ''}</td>
                    <td>${escapeHtml(ds.data_volume || '-')}</td>
                    <td>${escapeHtml(ds.verification_status || '-')}</td>
                    <td>-</td>
                </tr>`;
            }
        }
    }
    tbody.innerHTML = html;
}

// ==================== 数据需求 ====================
async function loadDemands() {
    const grid = document.getElementById('demands-grid');
    grid.innerHTML = '<div class="loading">加载中...</div>';

    let demands = [];
    if (USE_LOCAL) {
        demands = getLocalList(DEMANDS_STORAGE);
    } else {
        const data = await apiGet('/api/demands');
        if (data === null) { showToast('加载需求失败', 'error'); grid.innerHTML = '<div class="loading">加载失败</div>'; return; }
        demands = Array.isArray(data) ? data : (data.data || []);
    }

    if (!demands || demands.length === 0) {
        grid.innerHTML = '<div class="loading">暂无需求，点击「发布需求」创建</div>';
        return;
    }
    renderDemands(demands);
}

function renderDemands(demands) {
    const grid = document.getElementById('demands-grid');
    const statusMap = { 'open': 'open', 'matched': 'matched', 'closed': 'closed', '待匹配': 'open', '已匹配': 'matched', '已关闭': 'closed' };
    const statusBadgeMap = {
        'open': '<span class="badge badge-success">开放中</span>',
        'matched': '<span class="badge badge-info">已匹配</span>',
        'closed': '<span class="badge badge-warning">已关闭</span>'
    };
    grid.innerHTML = demands.map(d => {
        const status = d.status || 'open';
        const statusClass = statusMap[status] || 'open';
        const budgetText = d.budget ? `<span class="demand-budget">¥${escapeHtml(d.budget)}</span>` : '<span>面议</span>';
        return `<div class="demand-card status-${statusClass}">
            <div class="demand-card-title">${escapeHtml(d.title)}</div>
            ${d.description ? `<div class="demand-card-desc">${escapeHtml(d.description)}</div>` : ''}
            <div class="demand-card-meta">
                <span class="demand-meta-item"><strong>类型:</strong> ${escapeHtml(d.data_type || d.category || '-')}</span>
                <span class="demand-meta-item"><strong>地区:</strong> ${escapeHtml(d.region || '-')}</span>
                <span class="demand-meta-item"><strong>预算:</strong> ${budgetText}</span>
                <span class="demand-meta-item">${statusBadgeMap[status] || statusBadgeMap['open']}</span>
            </div>
            ${(d.contact_person || d.contact_phone) ? `<div class="demand-card-meta"><span class="demand-meta-item"><strong>联系人:</strong> ${escapeHtml(d.contact_person || '-')}</span><span class="demand-meta-item"><strong>电话:</strong> ${escapeHtml(d.contact_phone || '-')}</span></div>` : ''}
            <div class="demand-actions">
                <button class="btn btn-sm btn-primary" onclick="matchDemand(${d.id})">匹配平台</button>
                <button class="btn btn-sm btn-outline" onclick="deleteDemand(${d.id})">删除</button>
            </div>
        </div>`;
    }).join('');
}

function showDemandModal() {
    document.getElementById('demand-modal-title').textContent = '发布数据需求';
    document.getElementById('demand-id').value = '';
    document.getElementById('demand-title').value = '';
    document.getElementById('demand-description').value = '';
    document.getElementById('demand-data-type').value = '医疗';
    document.getElementById('demand-region').value = '全国';
    document.getElementById('demand-budget').value = '';
    document.getElementById('demand-contact-person').value = '';
    document.getElementById('demand-contact-phone').value = '';
    document.getElementById('demand-contact-email').value = '';
    openModal('demand-modal');
}

async function saveDemand() {
    const title = document.getElementById('demand-title').value.trim();
    const dataType = document.getElementById('demand-data-type').value;
    const region = document.getElementById('demand-region').value;
    const contactPerson = document.getElementById('demand-contact-person').value.trim();
    const contactPhone = document.getElementById('demand-contact-phone').value.trim();

    if (!title) { showToast('请填写需求标题', 'warning'); return; }
    if (!contactPerson) { showToast('请填写联系人', 'warning'); return; }
    if (!contactPhone) { showToast('请填写联系电话', 'warning'); return; }

    const body = {
        title,
        description: document.getElementById('demand-description').value.trim(),
        data_type: dataType,
        region,
        budget: document.getElementById('demand-budget').value || null,
        contact_person: contactPerson,
        contact_phone: contactPhone,
        contact_email: document.getElementById('demand-contact-email').value.trim() || null,
        status: 'open'
    };

    if (USE_LOCAL) {
        const list = getLocalList(DEMANDS_STORAGE);
        const newId = list.length > 0 ? Math.max(...list.map(d => d.id)) + 1 : 1;
        list.unshift({ id: newId, ...body, created_at: new Date().toISOString() });
        setLocalList(DEMANDS_STORAGE, list);
        showToast('需求已发布（本地）', 'success');
    } else {
        const result = await apiPost('/api/demands', body);
        if (!result) { showToast('发布失败，请重试', 'error'); return; }
        showToast('需求发布成功', 'success');
    }

    closeModal('demand-modal');
    loadDemands();
}

async function deleteDemand(id) {
    if (!confirm('确定删除该需求吗？')) return;
    if (USE_LOCAL) {
        let list = getLocalList(DEMANDS_STORAGE);
        list = list.filter(d => d.id !== id);
        setLocalList(DEMANDS_STORAGE, list);
        showToast('已删除（本地）', 'success');
        loadDemands();
        return;
    }
    const result = await apiDelete(`/api/demands/${id}`);
    if (result) { showToast('已删除', 'success'); loadDemands(); }
    else showToast('删除失败', 'error');
}

async function matchDemand(id) {
    showToast('正在匹配平台...', 'info');
    let result;
    if (USE_LOCAL) {
        // 本地模式：基于数据类型从本地数据集中匹配
        const list = getLocalList(DEMANDS_STORAGE);
        const demand = list.find(d => d.id === id);
        if (!demand) { showToast('需求不存在', 'error'); return; }
        const matched = LOCAL_DB.datasets.filter(ds => ds.category === demand.data_type).slice(0, 5);
        result = { demand, matches: matched.map(ds => ({ platform: ds.platform_code, dataset: ds.name, price: ds.price, score: 80 })) };
    } else {
        result = await apiPost(`/api/demands/${id}/match`);
        if (!result) { showToast('匹配失败', 'error'); return; }
    }
    renderMatchResult(result);
    openModal('demand-match-modal');
}

function renderMatchResult(result) {
    const body = document.getElementById('demand-match-body');
    const matches = result.matches || result.matched_platforms || [];
    const demand = result.demand || {};
    let html = `<div class="detail-section">
        <h4>需求信息</h4>
        <div class="detail-row"><div class="detail-label">标题</div><div class="detail-value">${escapeHtml(demand.title || '-')}</div></div>
        <div class="detail-row"><div class="detail-label">类型</div><div class="detail-value">${escapeHtml(demand.data_type || '-')}</div></div>
        <div class="detail-row"><div class="detail-label">地区</div><div class="detail-value">${escapeHtml(demand.region || '-')}</div></div>
    </div>`;
    html += `<div class="detail-section"><h4>匹配结果（${matches.length}个）</h4>`;
    if (matches.length === 0) {
        html += '<div class="loading">暂无匹配的平台</div>';
    } else {
        html += matches.map(m => `<div class="match-result-item">
            <div>
                <div class="match-result-platform">${escapeHtml(m.platform || m.platform_code || '-')}</div>
                <div class="match-result-info">${escapeHtml(m.dataset || m.dataset_name || '')}${m.price ? ' · ' + escapeHtml(m.price) : ''}</div>
            </div>
            <span class="match-score">${escapeHtml(String(m.score || m.match_score || '-'))}</span>
        </div>`).join('');
    }
    html += '</div>';
    body.innerHTML = html;
}

// ==================== 平台评分 ====================
async function loadRatings() {
    const grid = document.getElementById('ratings-grid');
    grid.innerHTML = '<div class="loading">加载中...</div>';

    let summaries = [];
    if (USE_LOCAL) {
        summaries = buildLocalRatingSummary();
    } else {
        const data = await apiGet('/api/ratings/summary');
        if (data === null) { showToast('加载评分失败', 'error'); grid.innerHTML = '<div class="loading">加载失败</div>'; return; }
        summaries = Array.isArray(data) ? data : (data.data || []);
    }

    if (!summaries || summaries.length === 0) {
        grid.innerHTML = '<div class="loading">暂无评分，点击「我要评分」参与评价</div>';
        return;
    }
    renderRatings(summaries);
}

function buildLocalRatingSummary() {
    const ratings = getLocalList(RATINGS_STORAGE);
    const map = {};
    ratings.forEach(r => {
        if (!map[r.platform_code]) map[r.platform_code] = { platform_code: r.platform_code, platform_name: r.platform_name, ratings: [] };
        map[r.platform_code].ratings.push(r);
    });
    return Object.values(map).map(item => {
        const rs = item.ratings;
        const avg = (arr) => arr.length ? (arr.reduce((a, b) => a + b, 0) / arr.length) : 0;
        return {
            platform_code: item.platform_code,
            platform_name: item.platform_name || item.platform_code,
            avg_score: avg(rs.map(r => (r.data_quality + r.service_quality + r.price) / 3)),
            count: rs.length,
            avg_data_quality: avg(rs.map(r => r.data_quality)),
            avg_service_quality: avg(rs.map(r => r.service_quality)),
            avg_price: avg(rs.map(r => r.price))
        };
    });
}

function renderRatings(summaries) {
    const grid = document.getElementById('ratings-grid');
    grid.innerHTML = summaries.map(s => `<div class="rating-card">
        <div class="rating-card-header">
            <span class="rating-platform-name">${escapeHtml(s.platform_name || s.platform_code)}</span>
            <span class="rating-count">${escapeHtml(String(s.count || 0))} 人评分</span>
        </div>
        <div class="rating-overall">
            <span class="rating-score">${escapeHtml(String((s.avg_score || 0).toFixed(1)))}</span>
            ${renderStars(s.avg_score || 0)}
        </div>
        <div class="rating-dimensions">
            <div class="rating-dim-row"><span class="rating-dim-label">数据质量</span><span class="rating-dim-value">${escapeHtml(String((s.avg_data_quality || 0).toFixed(1)))} / 5</span></div>
            <div class="rating-dim-row"><span class="rating-dim-label">服务质量</span><span class="rating-dim-value">${escapeHtml(String((s.avg_service_quality || 0).toFixed(1)))} / 5</span></div>
            <div class="rating-dim-row"><span class="rating-dim-label">价格合理性</span><span class="rating-dim-value">${escapeHtml(String((s.avg_price || 0).toFixed(1)))} / 5</span></div>
        </div>
    </div>`).join('');
}

async function showRatingModal() {
    // 重置表单
    document.getElementById('rating-data-quality').value = '0';
    document.getElementById('rating-service-quality').value = '0';
    document.getElementById('rating-price').value = '0';
    document.getElementById('rating-comment').value = '';
    document.querySelectorAll('.star-rating .star').forEach(s => s.classList.remove('active'));

    // 填充平台下拉
    const select = document.getElementById('rating-platform');
    select.innerHTML = '<option value="">请选择平台</option>';
    if (USE_LOCAL) {
        LOCAL_DB.platforms.forEach(p => {
            const opt = document.createElement('option');
            opt.value = p.code; opt.textContent = p.name;
            select.appendChild(opt);
        });
    } else {
        const data = await apiGet('/api/platforms');
        if (data && Array.isArray(data)) {
            data.forEach(p => {
                const opt = document.createElement('option');
                opt.value = p.code; opt.textContent = p.name;
                select.appendChild(opt);
            });
        }
    }
    openModal('rating-modal');
}

async function saveRating() {
    const platformCode = document.getElementById('rating-platform').value;
    const dataQuality = parseInt(document.getElementById('rating-data-quality').value);
    const serviceQuality = parseInt(document.getElementById('rating-service-quality').value);
    const price = parseInt(document.getElementById('rating-price').value);
    const comment = document.getElementById('rating-comment').value.trim();

    if (!platformCode) { showToast('请选择平台', 'warning'); return; }
    if (!dataQuality || !serviceQuality || !price) { showToast('请完成所有评分维度', 'warning'); return; }

    const platformName = document.getElementById('rating-platform').selectedOptions[0].textContent;
    const body = { platform_code: platformCode, platform_name: platformName, data_quality: dataQuality, service_quality: serviceQuality, price, comment };

    if (USE_LOCAL) {
        const list = getLocalList(RATINGS_STORAGE);
        list.push({ id: list.length + 1, ...body, created_at: new Date().toISOString() });
        setLocalList(RATINGS_STORAGE, list);
        showToast('评分已提交（本地）', 'success');
    } else {
        const result = await apiPost('/api/ratings', body);
        if (!result) { showToast('提交失败，请重试', 'error'); return; }
        showToast('评分提交成功', 'success');
    }

    closeModal('rating-modal');
    loadRatings();
}

// 星级评分点击（事件委托）
document.addEventListener('click', (e) => {
    if (e.target.classList.contains('star') && e.target.closest('.star-rating')) {
        const container = e.target.closest('.star-rating');
        const targetId = container.dataset.target;
        const value = parseInt(e.target.dataset.value);
        if (targetId) {
            const input = document.getElementById(targetId);
            if (input) input.value = value;
            container.querySelectorAll('.star').forEach(s => {
                s.classList.toggle('active', parseInt(s.dataset.value) <= value);
            });
        }
    }
});

// ==================== API密钥管理 ====================
let lastApiKeys = [];
async function loadApiKeys() {
    const tbody = document.getElementById('api-keys-tbody');
    tbody.innerHTML = '<tr><td colspan="6" class="loading">加载中...</td></tr>';

    let keys = [];
    if (USE_LOCAL) {
        keys = getLocalList(APIKEYS_STORAGE);
    } else {
        const data = await apiGet('/api/api-keys');
        if (data === null) { showToast('加载密钥失败', 'error'); tbody.innerHTML = '<tr><td colspan="6" class="loading">加载失败</td></tr>'; return; }
        keys = Array.isArray(data) ? data : (data.data || []);
    }

    lastApiKeys = keys || [];
    if (!keys || keys.length === 0) {
        tbody.innerHTML = '<tr><td colspan="6" class="loading">暂无密钥，点击「添加密钥」创建</td></tr>';
        return;
    }
    renderApiKeys(keys);
}

function renderApiKeys(keys) {
    const tbody = document.getElementById('api-keys-tbody');
    const platformMap = { hzde: '杭州数据交易所', bjde: '北京国际大数据交易所', dyde: '德阳数据交易所', shde: '上海数据交易所' };
    tbody.innerHTML = keys.map(k => {
        const status = k.status || 'active';
        const statusBadge = status === 'active'
            ? '<span class="status-badge active">启用</span>'
            : '<span class="status-badge inactive">禁用</span>';
        return `<tr>
            <td>${escapeHtml(platformMap[k.platform_code] || k.platform_code || k.platform || '-')}</td>
            <td><span class="apikey-masked">${escapeHtml(maskApiKey(k.api_key || k.key))}</span></td>
            <td>${statusBadge}</td>
            <td>${escapeHtml(k.description || '-')}</td>
            <td>${escapeHtml(k.created_at || '-')}</td>
            <td><div style="display:flex;gap:4px"><button class="btn btn-sm btn-outline" onclick="editApiKey(${k.id})">编辑</button><button class="btn btn-sm btn-danger" onclick="deleteApiKey(${k.id})">删除</button></div></td>
        </tr>`;
    }).join('');
}

function showApiKeyModal() {
    document.getElementById('apikey-modal-title').textContent = '添加API密钥';
    document.getElementById('apikey-id').value = '';
    document.getElementById('apikey-platform').value = '';
    document.getElementById('apikey-key').value = '';
    document.getElementById('apikey-secret').value = '';
    document.getElementById('apikey-description').value = '';
    document.getElementById('apikey-status').value = 'active';
    openModal('apikey-modal');
}

function editApiKey(id) {
    let key = null;
    if (USE_LOCAL) {
        key = getLocalList(APIKEYS_STORAGE).find(k => k.id === id);
    } else {
        key = lastApiKeys.find(k => k.id === id);
    }
    if (!key) { showToast('密钥不存在，请刷新列表后重试', 'error'); return; }

    document.getElementById('apikey-modal-title').textContent = '编辑API密钥';
    document.getElementById('apikey-id').value = key.id;
    document.getElementById('apikey-platform').value = key.platform_code || '';
    document.getElementById('apikey-key').value = key.api_key || key.key || '';
    document.getElementById('apikey-secret').value = key.secret || '';
    document.getElementById('apikey-description').value = key.description || '';
    document.getElementById('apikey-status').value = key.status || 'active';
    openModal('apikey-modal');
}

async function saveApiKey() {
    const platform = document.getElementById('apikey-platform').value;
    const apiKey = document.getElementById('apikey-key').value.trim();
    const id = document.getElementById('apikey-id').value;

    if (!platform) { showToast('请选择平台', 'warning'); return; }
    if (!apiKey) { showToast('请填写API Key', 'warning'); return; }

    const body = {
        platform_code: platform,
        api_key: apiKey,
        secret: document.getElementById('apikey-secret').value.trim() || null,
        description: document.getElementById('apikey-description').value.trim() || null,
        status: document.getElementById('apikey-status').value
    };

    if (USE_LOCAL) {
        const list = getLocalList(APIKEYS_STORAGE);
        if (id) {
            const idx = list.findIndex(k => k.id === parseInt(id));
            if (idx >= 0) list[idx] = { ...list[idx], ...body };
        } else {
            const newId = list.length > 0 ? Math.max(...list.map(k => k.id)) + 1 : 1;
            list.unshift({ id: newId, ...body, created_at: new Date().toISOString().slice(0, 19).replace('T', ' ') });
        }
        setLocalList(APIKEYS_STORAGE, list);
        showToast(id ? '密钥已更新（本地）' : '密钥已添加（本地）', 'success');
    } else {
        let result;
        if (id) result = await apiPut(`/api/api-keys/${id}`, body);
        else result = await apiPost('/api/api-keys', body);
        if (!result) { showToast('保存失败，请重试', 'error'); return; }
        showToast('保存成功', 'success');
    }

    closeModal('apikey-modal');
    loadApiKeys();
}

async function deleteApiKey(id) {
    if (!confirm('确定删除该密钥吗？')) return;
    if (USE_LOCAL) {
        let list = getLocalList(APIKEYS_STORAGE);
        list = list.filter(k => k.id !== id);
        setLocalList(APIKEYS_STORAGE, list);
        showToast('已删除（本地）', 'success');
        loadApiKeys();
        return;
    }
    const result = await apiDelete(`/api/api-keys/${id}`);
    if (result) { showToast('已删除', 'success'); loadApiKeys(); }
    else showToast('删除失败', 'error');
}

// ==================== 抓取调度 ====================
async function loadSchedule() {
    const list = document.getElementById('schedule-list');
    list.innerHTML = '<div class="loading">加载中...</div>';

    let schedules = [];
    let platforms = [];
    if (USE_LOCAL) {
        platforms = LOCAL_DB.platforms;
        const stored = getLocalList(SCHEDULE_STORAGE);
        schedules = platforms.map(p => {
            const cfg = stored.find(s => s.platform_code === p.code) || {};
            return {
                platform_code: p.code,
                platform_name: p.name,
                enabled: cfg.enabled !== undefined ? cfg.enabled : false,
                frequency: cfg.frequency || 'daily',
                last_run_at: cfg.last_run_at || '-',
                last_result: cfg.last_result || '-'
            };
        });
    } else {
        const data = await apiGet('/api/schedule');
        if (data === null) { showToast('加载调度失败', 'error'); list.innerHTML = '<div class="loading">加载失败</div>'; return; }
        schedules = Array.isArray(data) ? data : (data.data || []);
    }

    if (!schedules || schedules.length === 0) {
        list.innerHTML = '<div class="loading">暂无调度配置</div>';
        return;
    }
    renderSchedule(schedules);
}

function renderSchedule(schedules) {
    const list = document.getElementById('schedule-list');
    list.innerHTML = schedules.map(s => {
        const enabled = s.enabled === true || s.enabled === 'true';
        const lastResult = s.last_result;
        const resultBadge = lastResult === 'success' ? '<span class="badge badge-success">成功</span>'
            : lastResult === 'failed' ? '<span class="badge badge-danger">失败</span>'
            : '<span class="badge badge-warning">未运行</span>';
        return `<div class="schedule-card">
            <div class="schedule-platform">${escapeHtml(s.platform_name || s.platform_code)}<span class="schedule-platform-code">${escapeHtml(s.platform_code)}</span></div>
            <div class="schedule-details">
                <div class="schedule-detail-item"><span class="schedule-detail-label">上次运行</span><span class="schedule-detail-value">${escapeHtml(s.last_run_at || '-')}</span></div>
                <div class="schedule-detail-item"><span class="schedule-detail-label">上次结果</span><span class="schedule-detail-value">${resultBadge}</span></div>
                <div class="schedule-detail-item"><span class="schedule-detail-label">频率</span>
                    <select class="select" style="min-width:auto" onchange="changeScheduleFrequency('${escapeHtml(s.platform_code)}', this.value)">
                        <option value="daily" ${s.frequency === 'daily' ? 'selected' : ''}>每日</option>
                        <option value="weekly" ${s.frequency === 'weekly' ? 'selected' : ''}>每周</option>
                    </select>
                </div>
            </div>
            <div class="schedule-controls">
                <span class="toggle-label">${enabled ? '启用' : '禁用'}</span>
                <label class="toggle-switch">
                    <input type="checkbox" ${enabled ? 'checked' : ''} onchange="toggleSchedule('${escapeHtml(s.platform_code)}', this.checked)">
                    <span class="toggle-slider"></span>
                </label>
            </div>
        </div>`;
    }).join('');
}

async function toggleSchedule(platformCode, enabled) {
    if (USE_LOCAL) {
        const list = getLocalList(SCHEDULE_STORAGE);
        let cfg = list.find(s => s.platform_code === platformCode);
        if (!cfg) { cfg = { platform_code: platformCode, frequency: 'daily' }; list.push(cfg); }
        cfg.enabled = enabled;
        setLocalList(SCHEDULE_STORAGE, list);
        showToast(`${platformCode} 已${enabled ? '启用' : '禁用'}（本地）`, 'success');
        loadSchedule();
        return;
    }
    const result = await apiPost(`/api/schedule/${platformCode}`, { enabled });
    if (result) showToast(`${platformCode} 已${enabled ? '启用' : '禁用'}`, 'success');
    else showToast('操作失败', 'error');
    loadSchedule();
}

async function changeScheduleFrequency(platformCode, frequency) {
    if (USE_LOCAL) {
        const list = getLocalList(SCHEDULE_STORAGE);
        let cfg = list.find(s => s.platform_code === platformCode);
        if (!cfg) { cfg = { platform_code: platformCode }; list.push(cfg); }
        cfg.frequency = frequency;
        setLocalList(SCHEDULE_STORAGE, list);
        showToast(`${platformCode} 频率已设为${frequency === 'daily' ? '每日' : '每周'}（本地）`, 'success');
        return;
    }
    const result = await apiPost(`/api/schedule/${platformCode}`, { frequency });
    if (result) showToast('频率已更新', 'success');
    else showToast('更新失败', 'error');
}

async function runAllScrapeNow() {
    if (!confirm('确定立即执行全量抓取？该操作可能耗时较长。')) return;
    showToast('开始全量抓取...', 'info');
    if (USE_LOCAL) {
        // 本地模式：记录运行时间
        const list = getLocalList(SCHEDULE_STORAGE);
        const now = new Date().toISOString().slice(0, 19).replace('T', ' ');
        LOCAL_DB.platforms.forEach(p => {
            let cfg = list.find(s => s.platform_code === p.code);
            if (!cfg) { cfg = { platform_code: p.code, frequency: 'daily' }; list.push(cfg); }
            cfg.last_run_at = now;
            cfg.last_result = 'success';
        });
        setLocalList(SCHEDULE_STORAGE, list);
        showToast('全量抓取完成（本地模拟）', 'success');
        loadSchedule();
        return;
    }
    const result = await apiPost('/api/schedule/run-now');
    if (result) {
        showToast(result.message || '全量抓取已触发', 'success');
        loadSchedule();
    } else showToast('抓取请求失败', 'error');
}

// ==================== 实时联网抓取 ====================
async function realtimeScrape(platformCode) {
    if (USE_LOCAL) { showToast('实时抓取需要后端服务器支持', 'warning'); return; }
    const btn = document.getElementById('realtime-scrape-btn');
    closeRealtimeDropdown();
    if (btn) { btn.disabled = true; btn.textContent = '抓取中...'; }
    try {
        const result = await apiPost(`/api/realtime/scrape/${platformCode}`);
        if (!result) {
            showToast('实时抓取失败，请稍后重试', 'error');
        } else {
            const found = result.total_fetched ?? result.found ?? 0;
            const saved = result.saved ?? 0;
            showToast(`抓取完成：发现 ${found} 条数据，保存 ${saved} 条`, 'success');
            loadDatasets(); loadStats(); loadSources();
        }
    } catch (e) {
        showToast('实时抓取出错：' + e.message, 'error');
    } finally {
        if (btn) { btn.disabled = false; btn.textContent = '实时抓取数据 ▾'; }
    }
}

async function realtimeScrapeAll() {
    if (USE_LOCAL) { showToast('实时抓取需要后端服务器支持', 'warning'); return; }
    const btn = document.getElementById('realtime-scrape-btn');
    closeRealtimeDropdown();
    if (btn) { btn.disabled = true; btn.textContent = '抓取中...'; }
    try {
        const result = await apiPost('/api/realtime/scrape-all');
        if (!result) {
            showToast('全平台抓取失败，请稍后重试', 'error');
        } else {
            const found = result.total_fetched ?? result.found ?? 0;
            const saved = result.saved ?? 0;
            showToast(`全平台抓取完成：发现 ${found} 条数据，保存 ${saved} 条`, 'success');
            loadDatasets(); loadStats(); loadSources();
        }
    } catch (e) {
        showToast('全平台抓取出错：' + e.message, 'error');
    } finally {
        if (btn) { btn.disabled = false; btn.textContent = '实时抓取数据 ▾'; }
    }
}

async function realtimeFetchNews() {
    if (USE_LOCAL) { showToast('实时抓取资讯需要后端服务器支持', 'warning'); return; }
    const btn = document.getElementById('realtime-news-btn');
    if (btn) { btn.disabled = true; btn.textContent = '抓取中...'; }
    try {
        const result = await apiPost('/api/realtime/news');
        if (!result) {
            showToast('实时抓取资讯失败，请稍后重试', 'error');
        } else {
            const found = result.total_fetched ?? result.found ?? 0;
            const saved = result.saved ?? 0;
            showToast(`资讯抓取完成：发现 ${found} 条，保存 ${saved} 条`, 'success');
            loadNews(); loadStats();
        }
    } catch (e) {
        showToast('资讯抓取出错：' + e.message, 'error');
    } finally {
        if (btn) { btn.disabled = false; btn.textContent = '实时刷新资讯'; }
    }
}

// 实时抓取下拉菜单控制
function toggleRealtimeDropdown(e) {
    e.stopPropagation();
    const menu = document.getElementById('realtime-dropdown-menu');
    if (menu) menu.classList.toggle('active');
}
function closeRealtimeDropdown() {
    const menu = document.getElementById('realtime-dropdown-menu');
    if (menu) menu.classList.remove('active');
}
document.addEventListener('click', () => closeRealtimeDropdown());
