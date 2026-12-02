/* Kanto Coffee — Client Interactions */
(() => {
    'use strict';

    /* --- Per-Tab Multi-Account Session Propagation ----------------------- */
    const activeTabId = (document.body.dataset.tabId || '').trim();
    const withTab = (rawUrl) => {
        if (!activeTabId || !rawUrl) return rawUrl;
        try {
            const url = new URL(rawUrl, window.location.href);
            if (url.origin !== window.location.origin) return rawUrl;
            if (!url.pathname.startsWith('/portal/') && url.pathname !== '/logout/') return rawUrl;
            if (!url.searchParams.has('_tab')) {
                url.searchParams.set('_tab', activeTabId);
            }
            return url.pathname + url.search + url.hash;
        } catch {
            return rawUrl;
        }
    };

    const ensureFormTab = (form) => {
        if (!activeTabId || !form) return;
        const action = form.getAttribute('action') || window.location.pathname;
        try {
            const url = new URL(action, window.location.href);
            if (url.origin !== window.location.origin) return;
            if (!url.pathname.startsWith('/portal/') && url.pathname !== '/logout/') return;
        } catch {
            return;
        }
        let input = form.querySelector('input[name="_tab"]');
        if (!input) {
            input = document.createElement('input');
            input.type = 'hidden';
            input.name = '_tab';
            form.appendChild(input);
        }
        input.value = activeTabId;
    };

    if (activeTabId) {
        // Rewrite existing portal links & inject hidden _tab into all forms (covers onchange="this.form.submit()")
        document.querySelectorAll('a[href]').forEach((a) => {
            const href = a.getAttribute('href');
            if (href && !href.startsWith('#') && !href.startsWith('javascript:')) {
                const updated = withTab(href);
                if (updated !== href) a.setAttribute('href', updated);
            }
        });
        document.querySelectorAll('form').forEach(ensureFormTab);

        // Also guarantee dynamically-assigned form actions (e.g. payment modal) carry _tab
        document.addEventListener('submit', (e) => {
            if (e.target.tagName === 'FORM') ensureFormTab(e.target);
        }, true);
    }

    const peso = (n) => '₱' + Number(n || 0).toLocaleString('en-PH', {
        minimumFractionDigits: 2,
        maximumFractionDigits: 2,
    });

    /* --- Floating Toast Helper ------------------------------------------- */
    function showToast(message, type = 'success') {
        let stack = document.getElementById('toastStack');
        if (!stack) {
            stack = document.createElement('div');
            stack.id = 'toastStack';
            stack.className = 'toast-stack';
            document.body.appendChild(stack);
        }
        const el = document.createElement('div');
        el.className = `toast ${type === 'error' ? 'toast-error' : ''}`;
        el.textContent = message;
        stack.appendChild(el);
        setTimeout(() => {
            el.style.opacity = '0';
            el.style.transform = 'translateY(8px)';
            el.style.transition = 'all 0.25s ease';
            setTimeout(() => el.remove(), 260);
        }, 3200);
    }

    /* --- Alert Dismiss --------------------------------------------------- */
    document.addEventListener('click', (e) => {
        const btn = e.target.closest('[data-dismiss-alert]');
        if (btn) btn.closest('.alert')?.remove();
    });

    /* --- Mobile Portal Sidebar ------------------------------------------- */
    const sidebar = document.getElementById('portalSidebar');
    const backdrop = document.getElementById('sidebarBackdrop');
    const toggleSidebar = (open) => {
        sidebar?.classList.toggle('open', open);
        backdrop?.classList.toggle('open', open);
    };
    document.getElementById('mobileMenuBtn')?.addEventListener('click', () => toggleSidebar(true));
    backdrop?.addEventListener('click', () => toggleSidebar(false));

    /* --- Collapsible Drawer Panels (Add Product / Category / User) ------- */
    document.addEventListener('click', (e) => {
        const trigger = e.target.closest('[data-toggle-panel]');
        if (!trigger) return;
        const target = document.getElementById(trigger.dataset.togglePanel);
        if (!target) return;
        const willOpen = !target.classList.contains('open');
        document.querySelectorAll('.drawer-panel.open').forEach((p) => {
            if (p !== target) p.classList.remove('open');
        });
        target.classList.toggle('open', willOpen);
        if (willOpen) {
            target.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
        }
    });

    /* --- Password Visibility Toggle -------------------------------------- */
    document.addEventListener('click', (e) => {
        const btn = e.target.closest('[data-toggle-password]');
        if (!btn) return;
        const input = document.getElementById(btn.dataset.togglePassword);
        if (!input) return;
        input.type = input.type === 'password' ? 'text' : 'password';
    });

    /* --- Quantity Steppers ----------------------------------------------- */
    document.addEventListener('click', (e) => {
        const btn = e.target.closest('[data-step]');
        if (!btn) return;
        e.stopPropagation();
        const wrap = btn.closest('.qty-stepper');
        const input = wrap?.querySelector('input[type="number"]');
        if (!input) return;
        const min = parseInt(input.min || '1', 10);
        const max = parseInt(input.max || '999', 10);
        const next = Math.min(max, Math.max(min, parseInt(input.value || '1', 10) + parseInt(btn.dataset.step, 10)));
        if (next !== parseInt(input.value, 10)) {
            input.value = next;
            input.dispatchEvent(new Event('change', { bubbles: true }));
        }
    });

    /* --- Confirm Prompts on Forms ---------------------------------------- */
    document.addEventListener('submit', (e) => {
        const msg = e.target.dataset?.confirm;
        if (msg && !window.confirm(msg)) {
            e.preventDefault();
        }
    });

    /* --- Generic Modal Open / Close -------------------------------------- */
    function openModalEl(modal) {
        if (!modal) return;
        modal.classList.add('active');
        document.body.style.overflow = 'hidden';
    }
    function closeModalEl(modal) {
        if (!modal) return;
        modal.classList.remove('active');
        document.body.style.overflow = '';
        if (modal.hasAttribute('data-clear-query') && window.location.search) {
            const params = new URLSearchParams(window.location.search);
            params.delete('paid');
            params.delete('last');
            const qs = params.toString();
            window.history.replaceState({}, '', window.location.pathname + (qs ? `?${qs}` : ''));
        }
    }

    if (document.querySelector('[data-autoprint="1"]')) {
        window.addEventListener('load', () => {
            setTimeout(() => window.print(), 250);
        });
    }
    document.addEventListener('click', (e) => {
        const closer = e.target.closest('[data-close-modal]');
        if (closer) closeModalEl(closer.closest('.modal-overlay'));
        if (e.target.classList.contains('modal-overlay')) closeModalEl(e.target);
    });
    document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape') {
            document.querySelectorAll('.modal-overlay.active').forEach(closeModalEl);
        }
    });

    /* =====================================================================
       PUBLIC MENU: Live Search, Product Focus Modal, AJAX Add to Cart
       ===================================================================== */
    const menuSearch = document.getElementById('menuSearch');
    if (menuSearch) {
        menuSearch.addEventListener('input', () => {
            const q = menuSearch.value.trim().toLowerCase();
            let visibleTotal = 0;
            document.querySelectorAll('.category-section').forEach((sec) => {
                let secVisible = 0;
                sec.querySelectorAll('.figma-card').forEach((card) => {
                    const match = !q || (card.dataset.search || '').includes(q);
                    card.style.display = match ? '' : 'none';
                    if (match) secVisible++;
                });
                sec.style.display = secVisible ? '' : 'none';
                visibleTotal += secVisible;
            });
            const empty = document.getElementById('menuEmptySearch');
            if (empty) empty.style.display = visibleTotal ? 'none' : 'block';
        });
    }

    const productModal = document.getElementById('productModal');
    if (productModal) {
        document.addEventListener('click', (e) => {
            const card = e.target.closest('.figma-card');
            if (!card || e.target.closest('form, button, a, input')) return;
            const d = card.dataset;
            document.getElementById('modalName').textContent = d.name;
            document.getElementById('modalPrice').textContent = peso(d.price);
            document.getElementById('modalDesc').textContent = d.desc || 'Freshly prepared at Kanto Coffee.';
            document.getElementById('modalImg').src = d.img;
            document.getElementById('modalImg').alt = d.name;
            document.getElementById('modalCat').textContent = d.category;

            const stockNote = document.getElementById('modalStock');
            const form = document.getElementById('modalAddToCartForm');
            const outBtn = document.getElementById('modalOutBtn');
            const stock = parseInt(d.stock || '0', 10);

            if (stock > 0) {
                stockNote.textContent = stock <= 10 ? `Only ${stock} left in stock` : `${stock} available`;
                stockNote.style.color = stock <= 10 ? '#e09f3e' : '#81b29a';
                form.style.display = '';
                outBtn.style.display = 'none';
                form.action = d.addUrl;
                form.dataset.productId = d.id;
                const qty = document.getElementById('modalQty');
                qty.max = stock;
                qty.value = 1;
            } else {
                stockNote.textContent = 'Currently sold out';
                stockNote.style.color = '#e07a5f';
                form.style.display = 'none';
                outBtn.style.display = '';
            }
            openModalEl(productModal);
        });
    }

    /* =====================================================================
       PUBLIC MENU: Scroll Morphism Engine (iOS Liquid Glass Reveal + Banner Morph)
       ===================================================================== */
    const morphEls = document.querySelectorAll('[data-morph-card], [data-morph-reveal]');
    if (morphEls.length) {
        const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
        if (reduced || !('IntersectionObserver' in window)) {
            morphEls.forEach((el) => el.classList.add('is-morphed'));
        } else {
            const io = new IntersectionObserver((entries) => {
                entries.forEach((entry) => {
                    if (entry.isIntersecting) {
                        entry.target.classList.add('is-morphed');
                    } else if (entry.boundingClientRect.top > window.innerHeight * 0.92) {
                        // Gently re-arm cards below the fold so scrolling back down replays morphism
                        entry.target.classList.remove('is-morphed');
                    }
                });
            }, { threshold: 0.08, rootMargin: '0px 0px -30px 0px' });

            morphEls.forEach((el) => io.observe(el));

            // Continuous scroll-linked morphism for editorial banners & ambient glass orbs
            const banners = Array.from(document.querySelectorAll('[data-morph-banner]'));
            const sections = Array.from(document.querySelectorAll('[data-morph-section]'));
            const pills = Array.from(document.querySelectorAll('.cat-pill'));
            const orbs = Array.from(document.querySelectorAll('.glass-orb'));

            let ticking = false;
            const updateScrollMorph = () => {
                ticking = false;
                const vh = window.innerHeight || 800;
                const scrollY = window.scrollY || 0;

                // Subtle organic drift on background glass glow orbs
                orbs.forEach((orb, idx) => {
                    const dir = idx % 2 === 0 ? 1 : -1;
                    const dy = Math.sin(scrollY * 0.002 + idx * 1.4) * 34;
                    const dx = Math.cos(scrollY * 0.0015 + idx) * 28 * dir;
                    orb.style.transform = `translate3d(${dx.toFixed(1)}px, ${dy.toFixed(1)}px, 0)`;
                });

                // Editorial banner morphism: gentle radius morph, hero parallax, wordmark breath
                banners.forEach((banner) => {
                    const rect = banner.getBoundingClientRect();
                    const progress = Math.max(-1, Math.min(1, (rect.top + rect.height * 0.5 - vh * 0.5) / (vh * 0.75)));
                    const dist = Math.abs(progress);
                    const scale = 1 - dist * 0.032;
                    const radius = 22 + dist * 16;
                    banner.style.transform = `scale(${scale.toFixed(4)})`;
                    banner.style.borderRadius = `${radius.toFixed(1)}px`;

                    const hero = banner.querySelector('.editorial-hero-img');
                    if (hero) {
                        const isMobile = window.innerWidth <= 760;
                        const isCoffee = hero.classList.contains('editorial-hero-coffee');
                        if (isMobile) {
                            const basePct = isCoffee ? 6 : 15;
                            hero.style.transform = `translateY(${(basePct + progress * 4).toFixed(1)}%) scale(${(1 + (1 - dist) * 0.025).toFixed(3)})`;
                        } else {
                            const baseY = isCoffee ? 10 : 34;
                            hero.style.transform = `translateY(${(baseY + progress * 10).toFixed(1)}px) scale(${(1 + (1 - dist) * 0.035).toFixed(3)})`;
                        }
                    }
                    const leftW = banner.querySelector('.word-left');
                    const rightW = banner.querySelector('.word-right');
                    if (leftW && rightW) {
                        const shift = (dist * 12).toFixed(1);
                        leftW.style.transform = `translateX(-${shift}px)`;
                        rightW.style.transform = `translateX(${shift}px)`;
                    }
                });

                // Morph ambient palette & active pill as user scrolls between Coffee & Food sections
                let activeSec = sections[0];
                sections.forEach((sec) => {
                    if (sec.getBoundingClientRect().top <= vh * 0.42) activeSec = sec;
                });
                if (activeSec) {
                    document.body.classList.toggle('theme-food', activeSec.dataset.theme === 'food');
                    pills.forEach((pill) => {
                        pill.classList.toggle('active', pill.getAttribute('href') === `#${activeSec.id}`);
                    });
                }
            };

            window.addEventListener('scroll', () => {
                if (!ticking) {
                    ticking = true;
                    window.requestAnimationFrame(updateScrollMorph);
                }
            }, { passive: true });
            updateScrollMorph();
        }
    }

    document.addEventListener('submit', async (e) => {
        const form = e.target.closest('form[data-ajax-cart]');
        if (!form) return;
        e.preventDefault();
        const btn = form.querySelector('button[type="submit"]');
        if (btn) btn.disabled = true;
        try {
            const res = await fetch(form.action, {
                method: 'POST',
                headers: { 'X-Requested-With': 'XMLHttpRequest', 'Accept': 'application/json' },
                body: new FormData(form),
            });
            const data = await res.json();
            showToast(data.message, data.ok ? 'success' : 'error');
            if (data.ok) {
                document.querySelectorAll('[data-cart-badge]').forEach((b) => {
                    b.textContent = data.cart_count;
                    b.style.display = data.cart_count > 0 ? 'inline-flex' : 'none';
                });
                const pid = form.dataset.productId;
                if (pid) {
                    const pill = document.querySelector(`[data-in-cart="${pid}"]`);
                    if (pill) {
                        pill.textContent = `${data.in_cart} in cart`;
                        pill.style.display = 'inline-block';
                    }
                }
                if (form.id === 'modalAddToCartForm') closeModalEl(productModal);
            }
        } catch {
            form.submit();
        } finally {
            if (btn) btn.disabled = false;
        }
    });

    /* =====================================================================
       PUBLIC CART: Live Quantity Updates
       ===================================================================== */
    document.querySelectorAll('form[data-cart-qty]').forEach((form) => {
        const input = form.querySelector('input[name="quantity"]');
        if (!input) return;
        input.addEventListener('change', async () => {
            try {
                const res = await fetch(form.action, {
                    method: 'POST',
                    headers: { 'X-Requested-With': 'XMLHttpRequest', 'Accept': 'application/json' },
                    body: new FormData(form),
                });
                const data = await res.json();
                if (!data.ok) {
                    showToast(data.message, 'error');
                    window.location.reload();
                    return;
                }
                if (data.quantity === 0) {
                    window.location.reload();
                    return;
                }
                const row = form.closest('tr');
                if (row) row.querySelector('[data-line-subtotal]').textContent = '₱' + data.subtotal;
                document.querySelectorAll('[data-cart-total]').forEach((el) => (el.textContent = '₱' + data.total));
                document.querySelectorAll('[data-cart-badge]').forEach((b) => (b.textContent = data.cart_count));
            } catch {
                form.submit();
            }
        });
    });

    /* =====================================================================
       ORDER STATUS PAGE: Auto-Polling
       ===================================================================== */
    const tracker = document.getElementById('orderTracker');
    if (tracker && tracker.dataset.pollUrl && ['Pending', 'Confirmed'].includes(tracker.dataset.status)) {
        const pollMs = parseInt(tracker.dataset.pollSeconds || '10', 10) * 1000;
        setInterval(async () => {
            try {
                const res = await fetch(tracker.dataset.pollUrl, { headers: { 'Accept': 'application/json' } });
                if (!res.ok) return;
                const data = await res.json();
                if (data.status && data.status !== tracker.dataset.status) {
                    window.location.reload();
                }
            } catch { /* ignore transient network glitches */ }
        }, pollMs);
    }

    /* =====================================================================
       STAFF ORDERS BOARD: Live Polling + Complete Payment Modal
       ===================================================================== */
    const ordersBoard = document.getElementById('ordersBoard');
    if (ordersBoard && ordersBoard.dataset.feedUrl) {
        let lastPending = parseInt(ordersBoard.dataset.pending || '0', 10);
        let lastId = parseInt(ordersBoard.dataset.latestId || '0', 10);
        const banner = document.getElementById('newOrdersBanner');
        const pollMs = parseInt(ordersBoard.dataset.pollSeconds || '10', 10) * 1000;
        setInterval(async () => {
            try {
                const headers = { 'Accept': 'application/json' };
                if (activeTabId) headers['X-Kanto-Tab'] = activeTabId;
                const res = await fetch(withTab(ordersBoard.dataset.feedUrl), { headers });
                if (!res.ok) return;
                const data = await res.json();
                if (data.latest_id > lastId || data.pending !== lastPending) {
                    lastId = data.latest_id;
                    lastPending = data.pending;
                    if (banner) banner.style.display = 'flex';
                    showToast('New order activity detected — click Refresh to update.');
                }
            } catch { /* ignore */ }
        }, pollMs);
    }

    const payModal = document.getElementById('paymentModal');
    if (payModal) {
        let activeTotal = 0;
        const tenderedInput = document.getElementById('payTendered');
        const changeOut = document.getElementById('payChange');
        const cashBox = document.getElementById('payCashBox');
        const ewalletBox = document.getElementById('payEwalletBox');
        const ewalletProvider = document.getElementById('payEwalletProvider');
        const payReference = document.getElementById('payReference');

        const updateChange = () => {
            const val = parseFloat(tenderedInput.value);
            if (isNaN(val)) {
                changeOut.textContent = 'Exact amount';
                changeOut.style.color = '#6b655d';
            } else if (val < activeTotal) {
                changeOut.textContent = `Short by ${peso(activeTotal - val)}`;
                changeOut.style.color = '#c25539';
            } else {
                changeOut.textContent = `Change: ${peso(val - activeTotal)}`;
                changeOut.style.color = '#2d5a43';
            }
        };

        const syncPayMethod = (method) => {
            const isCash = method === 'CASH';
            const isEwallet = method === 'EWALLET';
            cashBox.style.display = isCash ? 'flex' : 'none';
            if (ewalletBox) ewalletBox.style.display = isEwallet ? 'flex' : 'none';
            if (ewalletProvider) ewalletProvider.required = isEwallet;
            if (payReference) payReference.required = isEwallet;
            if (!isCash) tenderedInput.value = '';
            else tenderedInput.value = activeTotal.toFixed(2);
            if (!isEwallet) {
                if (ewalletProvider) ewalletProvider.value = '';
                if (payReference) payReference.value = '';
            }
            updateChange();
        };

        document.addEventListener('click', (e) => {
            const btn = e.target.closest('[data-open-payment]');
            if (!btn) return;
            activeTotal = parseFloat(btn.dataset.total || '0');
            document.getElementById('payOrderTitle').textContent = `${btn.dataset.number} — ${btn.dataset.customer}`;
            document.getElementById('payOrderTotal').textContent = peso(activeTotal);
            document.getElementById('paymentForm').action = btn.dataset.url;
            payModal.querySelector('input[name="payment_method"][value="CASH"]').checked = true;
            syncPayMethod('CASH');
            openModalEl(payModal);
        });

        tenderedInput?.addEventListener('input', updateChange);
        payModal.querySelectorAll('input[name="payment_method"]').forEach((r) => {
            r.addEventListener('change', () => syncPayMethod(r.value));
        });

        payModal.querySelectorAll('[data-quick-cash]').forEach((btn) => {
            btn.addEventListener('click', () => {
                const amt = btn.dataset.quickCash === 'exact' ? activeTotal : parseFloat(btn.dataset.quickCash);
                tenderedInput.value = amt.toFixed(2);
                updateChange();
            });
        });
    }

    /* =====================================================================
       COUNTER POS: Multi-Item Ticket & Live Change Calculator
       ===================================================================== */
    const posApp = document.getElementById('posApp');
    if (posApp) {
        const ticket = new Map(); // id -> {id, name, price, stock, qty}
        const linesEl = document.getElementById('posLines');
        const totalEl = document.getElementById('posTotal');
        const itemsInput = document.getElementById('posItemsInput');
        const submitBtn = document.getElementById('posSubmit');
        const tenderedInput = document.getElementById('posTendered');
        const changeEl = document.getElementById('posChange');
        const cashRow = document.getElementById('posCashRow');
        const ewalletRow = document.getElementById('posEwalletRow');
        const posEwalletProvider = document.getElementById('posEwalletProvider');
        const posReference = document.getElementById('posReference');

        const ticketTotal = () => {
            let sum = 0;
            ticket.forEach((item) => (sum += item.price * item.qty));
            return sum;
        };

        const syncTiles = () => {
            posApp.querySelectorAll('.pos-tile').forEach((tile) => {
                const entry = ticket.get(tile.dataset.id);
                tile.classList.toggle('in-ticket', Boolean(entry));
                const badge = tile.querySelector('.pos-tile-qty');
                if (badge) badge.textContent = entry ? entry.qty : '';
            });
        };

        const syncChange = () => {
            const total = ticketTotal();
            const method = posApp.querySelector('input[name="payment_method"]:checked')?.value || 'CASH';
            const isCash = method === 'CASH';
            const isEwallet = method === 'EWALLET';
            cashRow.style.display = isCash ? 'flex' : 'none';
            if (ewalletRow) ewalletRow.style.display = isEwallet ? 'flex' : 'none';
            if (posEwalletProvider) posEwalletProvider.required = isEwallet;
            if (posReference) posReference.required = isEwallet;
            if (!isCash) {
                changeEl.textContent = '—';
                return;
            }
            const tendered = parseFloat(tenderedInput.value);
            if (isNaN(tendered)) {
                changeEl.textContent = 'Exact';
                changeEl.style.color = '#8c857b';
            } else if (tendered < total) {
                changeEl.textContent = `Short ${peso(total - tendered)}`;
                changeEl.style.color = '#e07a5f';
            } else {
                changeEl.textContent = peso(tendered - total);
                changeEl.style.color = '#81b29a';
            }
        };

        const renderTicket = () => {
            const total = ticketTotal();
            totalEl.textContent = peso(total);
            submitBtn.disabled = ticket.size === 0;
            itemsInput.value = JSON.stringify(Array.from(ticket.values()).map((i) => ({ id: i.id, qty: i.qty })));

            if (ticket.size === 0) {
                linesEl.innerHTML = '<div style="text-align:center;color:#8c857b;padding:24px 10px;font-size:13px;">Tap items on the left to start an order.</div>';
            } else {
                linesEl.innerHTML = '';
                ticket.forEach((item) => {
                    const row = document.createElement('div');
                    row.className = 'pos-line';
                    row.innerHTML = `
                        <div style="min-width:0;flex:1;">
                            <div style="font-size:13px;font-weight:700;color:#fff;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;"></div>
                            <div style="font-size:11px;color:#8c857b;">${peso(item.price)} each</div>
                        </div>
                        <div class="qty-stepper qty-stepper-dark">
                            <button type="button" data-pos-delta="-1" data-id="${item.id}">−</button>
                            <input type="number" value="${item.qty}" readonly>
                            <button type="button" data-pos-delta="1" data-id="${item.id}">+</button>
                        </div>
                        <div style="font-size:13px;font-weight:700;color:#81b29a;min-width:68px;text-align:right;">${peso(item.price * item.qty)}</div>
                    `;
                    row.querySelector('div > div').textContent = item.name;
                    linesEl.appendChild(row);
                });
            }
            syncTiles();
            syncChange();
        };

        posApp.addEventListener('click', (e) => {
            const tile = e.target.closest('.pos-tile');
            if (tile && !tile.disabled) {
                const id = tile.dataset.id;
                const stock = parseInt(tile.dataset.stock || '0', 10);
                const existing = ticket.get(id);
                if (existing) {
                    if (existing.qty >= stock) {
                        showToast(`Only ${stock} left of ${existing.name}.`, 'error');
                        return;
                    }
                    existing.qty++;
                } else {
                    ticket.set(id, {
                        id,
                        name: tile.dataset.name,
                        price: parseFloat(tile.dataset.price),
                        stock,
                        qty: 1,
                    });
                }
                renderTicket();
                return;
            }

            const deltaBtn = e.target.closest('[data-pos-delta]');
            if (deltaBtn) {
                const entry = ticket.get(deltaBtn.dataset.id);
                if (!entry) return;
                const next = entry.qty + parseInt(deltaBtn.dataset.posDelta, 10);
                if (next <= 0) ticket.delete(entry.id);
                else if (next > entry.stock) showToast(`Only ${entry.stock} left of ${entry.name}.`, 'error');
                else entry.qty = next;
                renderTicket();
            }
        });

        document.getElementById('posClear')?.addEventListener('click', () => {
            ticket.clear();
            tenderedInput.value = '';
            renderTicket();
        });

        tenderedInput?.addEventListener('input', syncChange);
        posApp.querySelectorAll('input[name="payment_method"]').forEach((r) => r.addEventListener('change', syncChange));

        posApp.querySelectorAll('[data-pos-cash]').forEach((btn) => {
            btn.addEventListener('click', () => {
                const v = btn.dataset.posCash === 'exact' ? ticketTotal() : parseFloat(btn.dataset.posCash);
                tenderedInput.value = v.toFixed(2);
                syncChange();
            });
        });

        // Category tabs & live search inside POS
        let activeCat = 'all';
        const posSearch = document.getElementById('posSearch');
        const filterPos = () => {
            const q = (posSearch?.value || '').trim().toLowerCase();
            posApp.querySelectorAll('.pos-tile').forEach((tile) => {
                const matchCat = activeCat === 'all' || tile.dataset.category === activeCat;
                const matchQ = !q || (tile.dataset.name || '').toLowerCase().includes(q);
                tile.style.display = matchCat && matchQ ? '' : 'none';
            });
        };
        posSearch?.addEventListener('input', filterPos);
        posApp.querySelectorAll('[data-pos-cat]').forEach((tab) => {
            tab.addEventListener('click', () => {
                activeCat = tab.dataset.posCat;
                posApp.querySelectorAll('[data-pos-cat]').forEach((t) => {
                    t.classList.toggle('btn-dark', t === tab);
                    t.classList.toggle('btn-ghost-light', t !== tab);
                });
                filterPos();
            });
        });

        renderTicket();
    }
})();
