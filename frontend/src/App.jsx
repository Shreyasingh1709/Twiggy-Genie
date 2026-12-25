import { useEffect, useRef, useState } from 'react';
import './App.css';

const base = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000';

const money = n => `₹${Number(n ?? 0).toLocaleString('en-IN')}`;

const list = (v, key) =>
  Array.isArray(v) ? v : (v?.[key] || v?.results || []);

const rid = r => r?.restaurant_id ?? r?.id;
const did = d => d?.dish_id ?? d?.id;
const oid = o => o?.order_id ?? o?.id;

const dishName = d => d?.dish_name || d?.name || did(d) || 'Dish';
const restaurantName = r => r?.name || r?.restaurant_name || 'Restaurant';

const orderRestaurantName = o => {
  const name = String(o?.restaurant_name || o?.restaurant?.name || '').trim();
  return name || 'Restaurant unavailable';
};

function cartRestaurantId(cart) {
  const items = cart?.items || [];
  if (!items.length) return '';

  const topLevel = String(cart?.restaurant_id ?? '').trim();
  const itemIds = Array.from(
    new Set(
      items
        .map(i => String(i?.restaurant_id ?? '').trim())
        .filter(Boolean)
    )
  );

  if (itemIds.length > 1) return '';
  if (itemIds.length === 1) {
    if (topLevel && topLevel !== itemIds[0]) return '';
    return itemIds[0];
  }
  return topLevel;
}

const splitAllergens = s =>
  Array.from(
    new Set(
      String(s || '')
        .split(',')
        .map(x => x.trim().toLowerCase())
        .filter(Boolean)
    )
  ).sort();

const normalizeAllergens = values =>
  Array.isArray(values)
    ? Array.from(
        new Set(
          values
            .map(x => String(x ?? '').trim().toLowerCase())
            .filter(Boolean)
        )
      ).sort()
    : [];

const DIET_OPTIONS = [
  { value: 'all', label: 'All' },
  { value: 'veg', label: 'Veg' },
  { value: 'nonveg', label: 'Non-veg' },
  { value: 'jain', label: 'Jain' },
  { value: 'egg', label: 'Egg' },
];

const VALID_DIETS = new Set(DIET_OPTIONS.map(o => o.value));
const VALID_PAGES = new Set([
  'Explore',
  'Menu',
  'Genie',
  'Cart',
  'History',
  'Track',
  'Profile',
  'Help',
  'Contact',
]);

const dietLabel = value => {
  const v = String(value || '').trim().toLowerCase();
  return DIET_OPTIONS.find(o => o.value === v)?.label || label(value);
};

function readBrowseState() {
  const params = new URLSearchParams(window.location.search);
  const rawPage = params.get('page') || 'Explore';
  const restaurantId = params.get('restaurant') || '';
  let page = VALID_PAGES.has(rawPage) ? rawPage : 'Explore';
  if (page === 'Menu' && !restaurantId) page = 'Explore';

  const rawDiet = (params.get('diet') || 'all').trim().toLowerCase();
  const diet = VALID_DIETS.has(rawDiet) ? rawDiet : 'all';

  return {
    page,
    restaurantId,
    city: params.get('city') || '',
    diet,
    minRating: params.get('min_rating') || '',
    minPrice: params.get('min_price') || '',
    maxPrice: params.get('max_price') || '',
    excludedAllergens: splitAllergens(params.get('exclude_allergens') || ''),
    query: params.get('q') || '',
  };
}

function buildBrowseUrl(state) {
  const params = new URLSearchParams();

  if (state.page && state.page !== 'Explore') params.set('page', state.page);
  if (state.page === 'Menu' && state.restaurantId) {
    params.set('restaurant', state.restaurantId);
  }
  if (state.city) params.set('city', state.city);
  if (state.diet && state.diet !== 'all') params.set('diet', state.diet);
  if (state.minRating !== '') params.set('min_rating', String(state.minRating));
  if (state.minPrice !== '') params.set('min_price', String(state.minPrice));
  if (state.maxPrice !== '') params.set('max_price', String(state.maxPrice));
  if (state.excludedAllergens?.length) {
    params.set('exclude_allergens', state.excludedAllergens.join(','));
  }
  if (state.query) params.set('q', state.query);

  const qs = params.toString();
  return `${window.location.pathname}${qs ? `?${qs}` : ''}`;
}

function validateFilterInputs({ minRating, minPrice, maxPrice }, includeRating) {
  if (includeRating && minRating !== '') {
    const r = Number(minRating);
    if (Number.isNaN(r) || r < 0 || r > 5) {
      return 'Minimum rating must be between 0 and 5.';
    }
  }

  const hasMin = minPrice !== '';
  const hasMax = maxPrice !== '';
  const minVal = hasMin ? Number(minPrice) : null;
  const maxVal = hasMax ? Number(maxPrice) : null;

  if (hasMin && (Number.isNaN(minVal) || minVal < 0)) {
    return 'Minimum price must be 0 or greater.';
  }
  if (hasMax && (Number.isNaN(maxVal) || maxVal < 0)) {
    return 'Maximum price must be 0 or greater.';
  }
  if (hasMin && hasMax && minVal > maxVal) {
    return 'Minimum price cannot be greater than maximum price.';
  }

  return '';
}

function dishMatchesFilters(d, { diet, minPrice, maxPrice }) {
  const dishDiet = String(d?.veg_type || d?.diet || '').trim().toLowerCase();

  if (diet === 'jain') {
    if (dishDiet !== 'veg' || !d?.jain_friendly) return false;
  } else if (diet && diet !== 'all') {
    if (dishDiet !== diet) return false;
  }

  const price = Number(d?.price);
  if (minPrice !== '' && (Number.isNaN(price) || price < Number(minPrice))) {
    return false;
  }
  if (maxPrice !== '' && (Number.isNaN(price) || price > Number(maxPrice))) {
    return false;
  }

  return true;
}

function allergenCheck(item, excludedAllergens) {
  const listed = normalizeAllergens(item?.allergens);
  if (!excludedAllergens.length) {
    return { status: 'none', listed, conflicts: [] };
  }
  if (!listed.length) {
    return { status: 'unknown', listed: [], conflicts: [] };
  }
  const conflicts = listed.filter(a => excludedAllergens.includes(a));
  return {
    status: conflicts.length ? 'conflict' : 'ok',
    listed,
    conflicts,
  };
}

function formatPriceRange(minPrice, maxPrice) {
  if (minPrice !== '' && maxPrice !== '') {
    return `${money(minPrice)} – ${money(maxPrice)}`;
  }
  if (minPrice !== '') return `From ${money(minPrice)}`;
  if (maxPrice !== '') return `Up to ${money(maxPrice)}`;
  return '';
}

const emptyCart = { items: [], total: 0 };
const status = o => String(o?.status || '').toUpperCase();
const terminal = o => ['DELIVERED', 'CANCELLED', 'CANCELED'].includes(status(o));

const label = s =>
  String(s || 'Unknown')
    .replaceAll('_', ' ')
    .toLowerCase()
    .replace(/^./, c => c.toUpperCase());

const date = s =>
  s
    ? new Date(s).toLocaleString('en-IN', {
        dateStyle: 'medium',
        timeStyle: 'short',
      })
    : 'Date unavailable';

const photos = [
  'https://images.unsplash.com/photo-1546069901-ba9599a7e63c?w=800&q=80',
  'https://images.unsplash.com/photo-1565557623262-b5b21fd53c0e?w=800&q=80',
  'https://images.unsplash.com/photo-1512058564366-18510be2db19?w=800&q=80',
  'https://images.unsplash.com/photo-1565299624946-b28f40a0ae38?w=800&q=80',
  'https://images.unsplash.com/photo-1563379091339-03246963d96c?w=800&q=80',
  'https://images.unsplash.com/photo-1555939594-58d7cb561ad1?w=800&q=80',
];

function cuisineText(r) {
  const v = r?.cuisine || r?.cuisines || '';
  return Array.isArray(v) ? v.join(', ') : String(v);
}

function photoFor(r) {
  const c = cuisineText(r).toLowerCase();

  if (/chinese|noodle/.test(c)) return photos[2];
  if (/pizza|italian/.test(c)) return photos[3];
  if (/biryani|north indian/.test(c)) return photos[1];
  if (/dessert|cafe/.test(c)) return photos[4];

  const hash = [...restaurantName(r)].reduce(
    (n, c) => n + c.charCodeAt(0),
    0
  );

  return photos[hash % photos.length];
}

function ProfileIcon() {
  return (
    <svg
      viewBox="0 0 24 24"
      width="23"
      height="23"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      aria-hidden="true"
    >
      <circle cx="12" cy="8" r="3.5" />
      <path d="M4.5 20c0-4.2 3-6.5 7.5-6.5s7.5 2.3 7.5 6.5" />
    </svg>
  );
}

function Dialog({ title, children, onClose }) {
  const ref = useRef(null);

  useEffect(() => {
    const el = ref.current;

    if (el && !el.open) el.showModal();

    return () => {
      if (el?.open) el.close();
    };
  }, []);

  function handleBackdropClick(e) {
    if (e.target !== e.currentTarget) return;

    const r = e.currentTarget.getBoundingClientRect();

    if (
      e.clientX < r.left ||
      e.clientX > r.right ||
      e.clientY < r.top ||
      e.clientY > r.bottom
    ) {
      onClose();
    }
  }

  return (
    <dialog
      ref={ref}
      className="dialog"
      aria-label={title}
      onCancel={e => {
        e.preventDefault();
        onClose();
      }}
      onClick={handleBackdropClick}
    >
      <h2>{title}</h2>
      {children}
    </dialog>
  );
}

function OrderSummary({ data }) {
  const items = data?.items || data?.order_items || [];

  return (
    <div className="order-summary">
      {items.length ? (
        items.map((i, n) => (
          <div className="line" key={`${i.dish_id ?? n}-${n}`}>
            <div>
              <strong>{dishName(i)}</strong>
              <p>Quantity: {i.quantity ?? '—'}</p>
            </div>

            <strong>
              {i.subtotal != null
                ? money(i.subtotal)
                : i.unit_price != null && i.quantity != null
                  ? money(i.unit_price * i.quantity)
                  : '—'}
            </strong>
          </div>
        ))
      ) : (
        <p>Item details unavailable.</p>
      )}

      <div className="line">
        <strong>Total</strong>
        <strong>{money(data?.total)}</strong>
      </div>
    </div>
  );
}

function OrderTimeline({ status: s }) {
  if (['CANCELLED', 'CANCELED'].includes(String(s).toUpperCase())) {
    return <p>Order cancelled.</p>;
  }

  const steps = [
    'PLACED',
    'ACCEPTED',
    'PREPARING',
    'OUT_FOR_DELIVERY',
    'DELIVERED',
  ];

  const index = steps.indexOf(String(s || '').toUpperCase());

  return (
    <ol className="order-timeline">
      {steps.map((step, i) => (
        <li key={step} className={index >= i ? 'reached' : ''}>
          <span className="timeline-dot" />
          {label(step)}
        </li>
      ))}
    </ol>
  );
}

function DietChips({ value, onChange }) {
  return (
    <div className="chip-row" role="group" aria-label="Diet filter">
      {DIET_OPTIONS.map(opt => {
        const active = value === opt.value;
        return (
          <button
            key={opt.value}
            type="button"
            className={'chip' + (active ? ' active' : '')}
            aria-pressed={active}
            onClick={() => onChange(opt.value)}
          >
            {opt.label}
          </button>
        );
      })}
    </div>
  );
}

function AllergenFilter({ options, selected, onToggle, onClear, compact = false }) {
  return (
    <div className={'allergen-panel' + (compact ? ' compact' : '')}>
      <div className="filter-panel-head">
        <span className="filter-label">Exclude allergens</span>
        <button
          type="button"
          className="link"
          disabled={!selected.length}
          onClick={onClear}
        >
          Clear all
        </button>
      </div>
      {options.length ? (
        <div className="chip-row" role="group" aria-label="Exclude allergens">
          {options.map(a => {
            const active = selected.includes(a);
            return (
              <button
                key={a}
                type="button"
                className={'chip allergen' + (active ? ' active' : '')}
                aria-pressed={active}
                onClick={() => onToggle(a)}
              >
                {label(a)}
              </button>
            );
          })}
        </div>
      ) : (
        <small>Allergen options unavailable.</small>
      )}
      <small className="filter-hint">
        {selected.length
          ? 'Dishes containing any selected allergen and dishes with unknown allergen data are hidden.'
          : 'No allergen filter applied. Clearing exclusions does not mean dishes are allergen-free.'}
      </small>
    </div>
  );
}

function FilterPanel({
  showRating,
  minRating,
  minPrice,
  maxPrice,
  onApply,
  onReset,
  onClose,
}) {
  const [draftRating, setDraftRating] = useState(minRating);
  const [draftMin, setDraftMin] = useState(minPrice);
  const [draftMax, setDraftMax] = useState(maxPrice);
  const [validationError, setValidationError] = useState('');

  useEffect(() => {
    setDraftRating(minRating);
    setDraftMin(minPrice);
    setDraftMax(maxPrice);
    setValidationError('');
  }, [minRating, minPrice, maxPrice]);

  function handleApply(e) {
    e.preventDefault();
    const err = validateFilterInputs(
      { minRating: draftRating, minPrice: draftMin, maxPrice: draftMax },
      showRating
    );
    if (err) {
      setValidationError(err);
      return;
    }
    setValidationError('');
    onApply({
      minRating: showRating ? draftRating.trim() : minRating,
      minPrice: draftMin.trim(),
      maxPrice: draftMax.trim(),
    });
  }

  return (
    <form className="filter-panel" onSubmit={handleApply} aria-label="Rating and price filters">
      <div className="filter-grid">
        {showRating && (
          <label>
            Minimum rating (0–5)
            <input
              type="number"
              min="0"
              max="5"
              step="0.1"
              placeholder="Any"
              value={draftRating}
              onChange={e => setDraftRating(e.target.value)}
            />
          </label>
        )}
        <label>
          Min dish price (₹)
          <input
            type="number"
            min="0"
            step="1"
            placeholder="0"
            value={draftMin}
            onChange={e => setDraftMin(e.target.value)}
          />
        </label>
        <label>
          Max dish price (₹)
          <input
            type="number"
            min="0"
            step="1"
            placeholder="Any"
            value={draftMax}
            onChange={e => setDraftMax(e.target.value)}
          />
        </label>
      </div>

      {validationError && <aside role="alert">{validationError}</aside>}

      <div className="inline">
        <button type="submit">Apply</button>
        <button
          type="button"
          className="secondary"
          onClick={() => {
            setDraftRating('');
            setDraftMin('');
            setDraftMax('');
            setValidationError('');
            onReset();
          }}
        >
          Reset
        </button>
        <button type="button" className="link" onClick={onClose}>
          Close
        </button>
      </div>
    </form>
  );
}

function ActiveFiltersBar({
  showRating,
  diet,
  minRating,
  minPrice,
  maxPrice,
  excludedAllergens,
  onClearDiet,
  onClearRating,
  onClearPrice,
  onRemoveAllergen,
  onResetAll,
}) {
  const priceText = formatPriceRange(minPrice, maxPrice);
  const items = [];

  if (diet && diet !== 'all') {
    items.push({ key: 'diet', text: `Diet: ${dietLabel(diet)}`, clear: onClearDiet });
  }
  if (showRating && minRating !== '') {
    items.push({ key: 'rating', text: `Rating: ${minRating}+`, clear: onClearRating });
  }
  if (priceText) {
    items.push({ key: 'price', text: `Price: ${priceText}`, clear: onClearPrice });
  }
  excludedAllergens.forEach(a => {
    items.push({
      key: `alg-${a}`,
      text: `No ${label(a)}`,
      clear: () => onRemoveAllergen(a),
    });
  });

  if (!items.length) return null;

  return (
    <div className="active-filters" aria-label="Active filters">
      {items.map(item => (
        <button
          key={item.key}
          type="button"
          className="active-filter-pill"
          onClick={item.clear}
          aria-label={`Remove filter ${item.text}`}
        >
          {item.text} ×
        </button>
      ))}
      <button type="button" className="link" onClick={onResetAll}>
        Reset all
      </button>
    </div>
  );
}

export default function App() {
  const [initialBrowse] = useState(readBrowseState);

  const [token, T] = useState(
    () => sessionStorage.getItem('access_token') || ''
  );
  const [profile, P] = useState(null);
  const [page, G] = useState(initialBrowse.page);
  const [error, E] = useState('');
  const [busy, B] = useState(false);
  const [notice, Notice] = useState('');

  const [email, Email] = useState('');
  const [password, Pass] = useState('');
  const [signup, S] = useState(false);

  const [city, C] = useState(initialBrowse.city || 'Bengaluru');
  const [searchCity, SearchCity] = useState(initialBrowse.city || 'Bengaluru');
  const [address, A] = useState('');

  const [browseDiet, setBrowseDiet] = useState(initialBrowse.diet);
  const [minRating, setMinRating] = useState(initialBrowse.minRating);
  const [minPrice, setMinPrice] = useState(initialBrowse.minPrice);
  const [maxPrice, setMaxPrice] = useState(initialBrowse.maxPrice);
  const [excludedAllergens, setExcludedAllergens] = useState(
    initialBrowse.excludedAllergens
  );
  const [availableAllergens, setAvailableAllergens] = useState([]);
  const [filtersOpen, setFiltersOpen] = useState(false);

  const [restaurants, R] = useState([]);
  const [query, Q] = useState(initialBrowse.query);
  const [selected, Sel] = useState(null);
  const [selectedId, setSelectedId] = useState(initialBrowse.restaurantId);
  const [menu, M] = useState([]);
  const [detail, Detail] = useState(null);
  const [menuErrors, MenuErrors] = useState({});

  const [cart, K] = useState(emptyCart);
  const [preview, V] = useState(null);
  const [approved, Ap] = useState(false);

  const [order, O] = useState(null);
  const [activeOrders, Active] = useState([]);
  const [history, History] = useState([]);
  const [cancelOpen, CancelOpen] = useState(false);
  const [editing, Edit] = useState(false);

  const [messages, Msg] = useState([]);
  const [message, Me] = useState('');

  const messagesRef = useRef(null);
  const sessionRef = useRef(token);
  const restaurantReqRef = useRef(0);
  sessionRef.current = token;

  const currentBrowseState = () => ({
    page,
    restaurantId: selectedId || rid(selected) || '',
    city: searchCity || city,
    diet: browseDiet,
    minRating,
    minPrice,
    maxPrice,
    excludedAllergens,
    query,
  });

  function syncUrl(overrides = {}, replace = true) {
    const next = { ...currentBrowseState(), ...overrides };
    const url = buildBrowseUrl(next);
    const current = window.location.pathname + window.location.search;
    if (url === current) return;
    if (replace) {
      window.history.replaceState(null, '', url);
    } else {
      window.history.pushState(null, '', url);
    }
  }

  async function api(path, method = 'GET', body, auth = token) {
    const headers = {};

    if (auth) headers.Authorization = `Bearer ${auth}`;

    const form = body instanceof URLSearchParams;

    if (body !== undefined && !form) {
      headers['Content-Type'] = 'application/json';
    }

    const res = await fetch(base + path, {
      method,
      headers,
      body:
        body === undefined
          ? undefined
          : form
            ? body
            : JSON.stringify(body),
    });

    const data = await res.json().catch(() => ({}));

    if (res.status === 401 && auth) {
      const msg = 'Your session expired. Please sign in again.';

      if (sessionStorage.getItem('access_token') === auth) {
        clearSession(msg);
      }

      throw Error(msg);
    }

    if (!res.ok) {
      const d = data.detail;

      if (typeof d === 'string') throw Error(d);

      if (Array.isArray(d)) {
        throw Error(d.map(x => x.msg || 'Invalid input').join('; '));
      }

      if (d && typeof d === 'object') {
        const suffix = d.conflicting_allergens?.length
          ? `: ${d.conflicting_allergens.join(', ')}`
          : '';

        throw Error((d.message || 'Request rejected') + suffix);
      }

      throw Error(`Request failed (${res.status})`);
    }

    return data;
  }

  async function run(fn, onError = E) {
    E('');
    Notice('');
    B(true);

    try {
      await fn();
    } catch (e) {
      if (e.message !== 'Your session expired. Please sign in again.') {
        onError(
          e.message === 'Failed to fetch'
            ? 'Cannot reach the API. Check FastAPI and CORS settings.'
            : e.message
        );
      }
    } finally {
      B(false);
    }
  }

  function nav(p, urlOverrides = {}, replace = false) {
    G(p);
    E('');
    Notice('');
    MenuErrors({});
    Detail(null);
    CancelOpen(false);
    Edit(false);
    setFiltersOpen(false);
    syncUrl({ page: p, ...urlOverrides }, replace);
    window.scrollTo({ top: 0, behavior: 'auto' });
  }

  async function loadCart() {
    const data = await api('/api/cart');
    K(data);
    V(null);
    Ap(false);
  }

  async function loadAllergens() {
    try {
      const data = await api('/api/restaurants/allergens');
      const items = normalizeAllergens(data?.allergens);
      if (items.length) setAvailableAllergens(items);
    } catch {
      // Fall back to allergens observed on loaded menus/cart items.
    }
  }

  async function loadRestaurants(c, filters = {}) {
    const reqId = ++restaurantReqRef.current;
    const d = filters.diet ?? browseDiet;
    const rMin = filters.minRating ?? minRating;
    const pMin = filters.minPrice ?? minPrice;
    const pMax = filters.maxPrice ?? maxPrice;

    const params = new URLSearchParams({ city: c });
    if (d && d !== 'all') params.set('diet', d);
    if (rMin !== '') params.set('min_rating', String(rMin));
    if (pMin !== '') params.set('min_price', String(pMin));
    if (pMax !== '') params.set('max_price', String(pMax));

    const data = await api('/api/restaurants?' + params.toString());

    if (reqId !== restaurantReqRef.current) return;
    R(list(data, 'restaurants'));
    SearchCity(c);
  }

  async function loadMenuById(restaurantId, fallbackRestaurant = null) {
    const data = await api(
      `/api/restaurants/${encodeURIComponent(restaurantId)}/menu`
    );

    const dishes = list(data, 'dishes');
    const resolved = dishes.length ? dishes : list(data, 'menu');
    M(resolved);
    Sel(data?.restaurant || fallbackRestaurant || { id: restaurantId });
    setSelectedId(restaurantId);

    const seen = normalizeAllergens(
      resolved.flatMap(d => (Array.isArray(d?.allergens) ? d.allergens : []))
    );
    if (seen.length) {
      setAvailableAllergens(prev =>
        normalizeAllergens([...prev, ...seen])
      );
    }
  }

  async function loadActive() {
    const data = await api('/api/orders/active');

    if (sessionRef.current === token) {
      Active(list(data, 'orders').filter(o => !terminal(o)));
    }
  }

  async function loadHistory() {
    const data = await api('/api/orders/history');
    History(list(data, 'orders'));
  }

  async function openTrack(id) {
    await run(async () => {
      const result = await api(`/api/orders/${encodeURIComponent(id)}`);
      O(result);
      nav('Track');
    });
  }

  function openHistory() {
    nav('History');
    run(loadHistory);
  }

  useEffect(() => {
    if (!token) return;

    const init = readBrowseState();

    run(async () => {
      const p = await api('/api/auth/me');
      P(p);

      const c = init.city || p.city || 'Bengaluru';
      C(c);
      SearchCity(c);

      await loadAllergens();
      await loadRestaurants(c, {
        diet: init.diet,
        minRating: init.minRating,
        minPrice: init.minPrice,
        maxPrice: init.maxPrice,
      });

      if (init.page === 'Menu' && init.restaurantId) {
        await loadMenuById(init.restaurantId);
      }

      await loadCart();
      await loadActive();
      if (init.page === 'History') {
        await loadHistory();
      }
    });
  }, [token]);

  useEffect(() => {
    function handlePopState() {
      const s = readBrowseState();
      G(s.page);
      setBrowseDiet(s.diet);
      setMinRating(s.minRating);
      setMinPrice(s.minPrice);
      setMaxPrice(s.maxPrice);
      setExcludedAllergens(s.excludedAllergens);
      Q(s.query);
      setSelectedId(s.restaurantId);
      setFiltersOpen(false);
      Detail(null);
      MenuErrors({});
      E('');
      Notice('');

      const targetCity = s.city || profile?.city || 'Bengaluru';
      C(targetCity);

      if (!sessionRef.current) return;

      if (s.page === 'Explore') {
        run(() =>
          loadRestaurants(targetCity, {
            diet: s.diet,
            minRating: s.minRating,
            minPrice: s.minPrice,
            maxPrice: s.maxPrice,
          })
        );
      } else if (s.page === 'Menu' && s.restaurantId) {
        if (rid(selected) !== s.restaurantId) {
          run(() => loadMenuById(s.restaurantId));
        }
      }
    }

    window.addEventListener('popstate', handlePopState);
    return () => window.removeEventListener('popstate', handlePopState);
  }, [profile, selected, token]);

  // Poll across pages without overlapping requests.
  useEffect(() => {
    if (!token || !activeOrders.length) return;

    let stopped = false;
    let pending = false;

    const timer = setInterval(async () => {
      if (pending) return;
      pending = true;

      try {
        const data = await api('/api/orders/active');

        if (stopped || sessionRef.current !== token) return;

        const orders = list(data, 'orders').filter(o => !terminal(o));
        Active(orders);

        // Refresh the selected order, including its final status.
        if (page === 'Track' && oid(order) != null && !cancelOpen) {
          const result = await api(
            `/api/orders/${encodeURIComponent(oid(order))}`
          );

          if (!stopped) O(result);
        }
      } catch {
        // Retry on the next poll.
      } finally {
        pending = false;
      }
    }, 10000);

    return () => {
      stopped = true;
      clearInterval(timer);
    };
  }, [token, activeOrders.length, page, oid(order), cancelOpen]);

  useEffect(() => {
    if (page === 'Genie' && messagesRef.current) {
      messagesRef.current.scrollTop = messagesRef.current.scrollHeight;
    }
  }, [messages, page, busy]);

  function profilePayload() {
    return {
      city: city.trim(),
      address: address.trim() || null,
    };
  }

  async function auth(e) {
    e.preventDefault();

    await run(async () => {
      if (signup) {
        await api(
          '/api/auth/signup',
          'POST',
          { email, password, ...profilePayload() },
          ''
        );
      }

      const data = await api(
        '/api/auth/token',
        'POST',
        new URLSearchParams({ username: email, password }),
        ''
      );

      sessionStorage.setItem('access_token', data.access_token);
      Pass('');
      T(data.access_token);
      nav('Explore');
    });
  }

  function clearSession(msg = '') {
    sessionStorage.removeItem('access_token');
    sessionRef.current = '';

    T('');
    P(null);
    K(emptyCart);
    Sel(null);
    setSelectedId('');
    M([]);
    R([]);
    Msg([]);
    Me('');
    O(null);
    Active([]);
    History([]);
    V(null);
    Ap(false);
    Pass('');
    Q('');
    setBrowseDiet('all');
    setMinRating('');
    setMinPrice('');
    setMaxPrice('');
    setExcludedAllergens([]);
    setFiltersOpen(false);
    S(false);

    nav('Explore', {
      restaurantId: '',
      diet: 'all',
      minRating: '',
      minPrice: '',
      maxPrice: '',
      excludedAllergens: [],
      query: '',
      city: '',
    }, true);
    E(msg);
  }

  async function openMenu(r) {
    const id = rid(r);
    await run(async () => {
      await loadMenuById(id, r);
      nav('Menu', { restaurantId: id }, false);
    });
  }

  async function addMoreItems() {
    const targetId = cartRestaurantId(cart);
    if (!targetId) return;
    await openMenu({ id: targetId });
  }

  function backToExplore() {
    const targetCity = searchCity || city || 'Bengaluru';
    nav('Explore', { restaurantId: '', city: targetCity }, false);
    run(() =>
      loadRestaurants(targetCity, {
        diet: browseDiet,
        minRating,
        minPrice,
        maxPrice,
      })
    );
  }

  function handleDietChange(nextDiet) {
    setBrowseDiet(nextDiet);
    syncUrl({ diet: nextDiet }, true);
    if (page === 'Explore') {
      const targetCity = searchCity || city || 'Bengaluru';
      run(() =>
        loadRestaurants(targetCity, {
          diet: nextDiet,
          minRating,
          minPrice,
          maxPrice,
        })
      );
    }
  }

  function toggleAllergen(name) {
    const key = name.trim().toLowerCase();
    const next = excludedAllergens.includes(key)
      ? excludedAllergens.filter(a => a !== key)
      : normalizeAllergens([...excludedAllergens, key]);
    setExcludedAllergens(next);
    syncUrl({ excludedAllergens: next }, true);
  }

  function clearAllergens() {
    setExcludedAllergens([]);
    syncUrl({ excludedAllergens: [] }, true);
  }

  function applyFilters({ minRating: nextRating, minPrice: nextMin, maxPrice: nextMax }) {
    setMinRating(nextRating);
    setMinPrice(nextMin);
    setMaxPrice(nextMax);
    setFiltersOpen(false);
    syncUrl(
      { minRating: nextRating, minPrice: nextMin, maxPrice: nextMax },
      true
    );
    if (page === 'Explore') {
      const targetCity = searchCity || city || 'Bengaluru';
      run(() =>
        loadRestaurants(targetCity, {
          diet: browseDiet,
          minRating: nextRating,
          minPrice: nextMin,
          maxPrice: nextMax,
        })
      );
    }
  }

  function resetPanelFilters() {
    const nextRating = page === 'Explore' ? '' : minRating;
    applyFilters({ minRating: nextRating, minPrice: '', maxPrice: '' });
  }

  function clearPriceFilter() {
    applyFilters({ minRating, minPrice: '', maxPrice: '' });
  }

  function clearRatingFilter() {
    applyFilters({ minRating: '', minPrice, maxPrice });
  }

  function resetAllFilters() {
    setBrowseDiet('all');
    setMinRating('');
    setMinPrice('');
    setMaxPrice('');
    setExcludedAllergens([]);
    Q('');
    setFiltersOpen(false);
    syncUrl(
      {
        diet: 'all',
        minRating: '',
        minPrice: '',
        maxPrice: '',
        excludedAllergens: [],
        query: '',
      },
      true
    );
    if (page === 'Explore') {
      const targetCity = searchCity || city || 'Bengaluru';
      run(() =>
        loadRestaurants(targetCity, {
          diet: 'all',
          minRating: '',
          minPrice: '',
          maxPrice: '',
        })
      );
    }
  }

  async function changeDish(d) {
    const key = did(d);
    MenuErrors(prev => ({ ...prev, [key]: '' }));

    await run(
      async () => {
        await api('/api/cart/items', 'POST', {
          dish_id: key,
          quantity: 1,
        });

        await loadCart();
        Notice(`${dishName(d)} added to your cart.`);
      },
      msg => MenuErrors(prev => ({ ...prev, [key]: msg }))
    );
  }

  async function adjust(i, qty) {
    await run(async () => {
      const path = `/api/cart/items/${encodeURIComponent(i.dish_id)}`;

      await api(
        qty <= 0 ? path : `${path}?quantity=${qty}`,
        qty <= 0 ? 'DELETE' : 'PATCH'
      );

      await loadCart();
    });
  }

  async function send(e) {
    e.preventDefault();

    const m = message.trim();
    if (!m || busy) return;

    const history = messages.slice(-30);

    Msg(prev => [...prev, { role: 'user', content: m }]);
    Me('');

    await run(
      async () => {
        const data = await api('/api/chat', 'POST', {
          message: m,
          history,
        });

        Msg(prev => [
          ...prev,
          {
            role: 'assistant',
            content: data.reply || 'No response returned.',
          },
        ]);

        await loadCart();
      },
      msg =>
        Msg(prev => [
          ...prev,
          { role: 'assistant', content: `Request failed: ${msg}` },
        ])
    );
  }

  async function checkout() {
    await run(async () => {
      V(await api('/api/orders/preview', 'POST'));
      Ap(false);
    });
  }

  async function place() {
    await run(async () => {
      const confirmation_id = preview?.confirmation_id;

      if (!confirmation_id) {
        throw Error('Preview did not return a confirmation ID.');
      }

      const total = Number(preview.total);

      if (total > 2000 && !approved) {
        throw Error('Confirm the high-value order first.');
      }

      const result = await api('/api/orders/place', 'POST', {
        confirmation_id,
        ...(total > 2000 ? { high_value_confirmed_total: total } : {}),
      });

      O(result);
      nav('Track');
      await loadCart();
      await loadActive();
    });
  }

  async function track(cancel = false) {
    await run(async () => {
      if (oid(order) == null) throw Error('No order to track.');

      const result = await api(
        `/api/orders/${encodeURIComponent(oid(order))}${cancel ? '/cancel' : ''}`,
        cancel ? 'POST' : 'GET'
      );

      O(result);
      CancelOpen(false);
      await loadActive();
    });
  }

  function startEdit() {
    C(profile?.city || '');
    A(profile?.address || '');
    E('');
    Edit(true);
  }

  async function saveProfile(e) {
    e.preventDefault();

    await run(async () => {
      await api('/api/auth/me', 'PUT', profilePayload());

      const p = await api('/api/auth/me');

      P(p);
      C(p.city || 'Bengaluru');
      Edit(false);
      Notice('Profile updated.');
      await loadRestaurants(p.city || 'Bengaluru');
    });
  }

  function preferenceFields() {
    return (
      <>
        <label>
          City
          <input required value={city} onChange={e => C(e.target.value)} />
        </label>

        <label>
          Address
          <input value={address} onChange={e => A(e.target.value)} />
        </label>
      </>
    );
  }

  if (!token) {
    return (
      <div className="auth">
        <div className="authcard">
          <div className="brand">✦ Twiggy <span>Genie</span></div>
          <div className="eyebrow">FOOD, INTELLIGENTLY</div>
          <h1>{signup ? 'Create your account' : 'Welcome back'}</h1>
          <p>Discover meals and order with your personal food assistant.</p>

          <form onSubmit={auth}>
            <label>
              Email
              <input
                type="email"
                required
                value={email}
                onChange={e => Email(e.target.value)}
              />
            </label>

            <label>
              Password
              <input
                type="password"
                required
                minLength={signup ? 8 : 1}
                value={password}
                onChange={e => Pass(e.target.value)}
              />
            </label>

            {signup && preferenceFields()}
            {error && <aside role="alert">{error}</aside>}

            <button disabled={busy}>
              {signup ? 'Create account' : 'Sign in'}
            </button>
          </form>

          <button
            className="link"
            onClick={() => {
              S(!signup);
              E('');
            }}
          >
            {signup
              ? 'Already registered? Sign in'
              : 'New here? Create an account'}
          </button>
        </div>
      </div>
    );
  }

  const matches = restaurants.filter(r =>
    `${restaurantName(r)} ${cuisineText(r)}`
      .toLowerCase()
      .includes(query.trim().toLowerCase())
  );

  const homeFilterCount =
    (minRating !== '' ? 1 : 0) +
    (minPrice !== '' || maxPrice !== '' ? 1 : 0);

  const menuFilterCount = minPrice !== '' || maxPrice !== '' ? 1 : 0;

  const allergenOptions = normalizeAllergens([
    ...availableAllergens,
    ...menu.flatMap(d => (Array.isArray(d?.allergens) ? d.allergens : [])),
    ...(cart.items || []).flatMap(i =>
      Array.isArray(i?.allergens) ? i.allergens : []
    ),
    ...excludedAllergens,
  ]);

  const menuDietPriceMatches = menu.filter(d =>
    dishMatchesFilters(d, { diet: browseDiet, minPrice, maxPrice })
  );

  const menuWithAllergenStatus = menuDietPriceMatches.map(d => ({
    dish: d,
    check: allergenCheck(d, excludedAllergens),
  }));
  const hiddenUnknownCount = menuWithAllergenStatus.filter(
    x => x.check.status === 'unknown'
  ).length;
  const hiddenConflictCount = menuWithAllergenStatus.filter(
    x => x.check.status === 'conflict'
  ).length;
  const visibleMenu = menuWithAllergenStatus
    .filter(x => x.check.status !== 'unknown' && x.check.status !== 'conflict')
    .map(x => x.dish);

  const cartChecks = (cart.items || []).map(item => ({
    item,
    check: allergenCheck(item, excludedAllergens),
  }));
  const flaggedCartItems = cartChecks.filter(
    x => x.check.status === 'conflict' || x.check.status === 'unknown'
  );
  const resolvedCartRestaurantId = cartRestaurantId(cart);

  const active = activeOrders[0];

  return (
    <>
      <header>
        <div className="brand">✦ Twiggy <span>Genie</span></div>

        <nav aria-label="Main navigation">
          {['Explore', 'Genie', 'Cart', 'History'].map(p => (
            <button
              key={p}
              className={
                page === p || (page === 'Menu' && p === 'Explore')
                  ? 'active'
                  : ''
              }
              onClick={() =>
                p === 'History'
                  ? openHistory()
                  : p === 'Explore' && page === 'Menu'
                    ? backToExplore()
                    : nav(p)
              }
            >
              {p}{p === 'Cart' ? ` (${cart.items?.length || 0})` : ''}
            </button>
          ))}
        </nav>

        <button
          className={'profile-icon ' + (page === 'Profile' ? 'active' : '')}
          aria-label="Open profile"
          onClick={() => nav('Profile')}
        >
          <ProfileIcon />
        </button>
      </header>

      <main>
        {error && !cancelOpen && <aside role="alert">{error}</aside>}
        {notice && <div className="notice" role="status">{notice}</div>}

        {page === 'Explore' && (
          <>
            <section className="hero">
              <div className="eyebrow">YOUR FOOD DISCOVERY</div>
              <h1>Find your next favourite meal.</h1>
              <p>
                Explore restaurants or ask Genie to find something
                that fits your preferences.
              </p>
              <button onClick={() => nav('Genie')}>Ask Genie →</button>
            </section>

            <div className="toolbar">
              <h2>Restaurants</h2>
              <form
                className="inline"
                onSubmit={e => {
                  e.preventDefault();
                  const nextCity = city.trim();
                  syncUrl({ city: nextCity }, true);
                  run(() => loadRestaurants(nextCity));
                }}
              >
                <input
                  aria-label="City"
                  required
                  value={city}
                  onChange={e => C(e.target.value)}
                />
                <button disabled={busy}>Search city</button>
              </form>
            </div>

            <div className="browse-controls">
              <DietChips value={browseDiet} onChange={handleDietChange} />
              <button
                type="button"
                className={
                  'secondary filter-toggle' + (filtersOpen || homeFilterCount ? ' active' : '')
                }
                aria-expanded={filtersOpen}
                onClick={() => setFiltersOpen(o => !o)}
              >
                Filters{homeFilterCount ? ` (${homeFilterCount})` : ''}
              </button>
            </div>

            {filtersOpen && (
              <FilterPanel
                showRating
                minRating={minRating}
                minPrice={minPrice}
                maxPrice={maxPrice}
                onApply={applyFilters}
                onReset={resetPanelFilters}
                onClose={() => setFiltersOpen(false)}
              />
            )}

            <ActiveFiltersBar
              showRating
              diet={browseDiet}
              minRating={minRating}
              minPrice={minPrice}
              maxPrice={maxPrice}
              excludedAllergens={[]}
              onClearDiet={() => handleDietChange('all')}
              onClearRating={clearRatingFilter}
              onClearPrice={clearPriceFilter}
              onRemoveAllergen={toggleAllergen}
              onResetAll={resetAllFilters}
            />

            <input
              className="filter"
              placeholder="Filter by restaurant or cuisine"
              value={query}
              onChange={e => {
                Q(e.target.value);
                syncUrl({ query: e.target.value }, true);
              }}
            />

            <div className="cards">
              {matches.map(r => (
                <article key={rid(r)}>
                  <div className="food-photo">
                    <img
                      src={photoFor(r)}
                      alt="Illustrative food photograph"
                      loading="lazy"
                      onError={e => {
                        e.currentTarget.style.display = 'none';
                      }}
                    />
                  </div>
                  <small>Illustrative photo</small>
                  <h3>{restaurantName(r)}</h3>
                  <p>{cuisineText(r) || 'Cuisine'} · {r.city || searchCity}</p>
                  <p>Rating: {r.rating ?? '—'}</p>
                  <button disabled={busy} onClick={() => openMenu(r)}>
                    View menu
                  </button>
                </article>
              ))}
            </div>

            {!matches.length && !busy && (
              <div className="empty-state">
                <p>No matching restaurants found for your current filters.</p>
                <button type="button" className="secondary" onClick={resetAllFilters}>
                  Reset all filters
                </button>
              </div>
            )}
          </>
        )}

        {page === 'Menu' && (
          <>
            <button className="link" onClick={backToExplore}>
              ← Restaurants
            </button>
            <div className="menu-header">
              <div>
                <h1>{restaurantName(selected)}</h1>
                <p>
                  {[
                    cuisineText(selected),
                    selected?.city,
                    selected?.rating != null ? `Rating: ${selected.rating}` : null,
                  ]
                    .filter(Boolean)
                    .join(' · ')}
                </p>
              </div>
            </div>

            {selected?.is_open === false && (
              <aside role="status">
                This restaurant is currently closed and cannot accept new orders.
              </aside>
            )}

            <div className="browse-controls">
              <DietChips value={browseDiet} onChange={handleDietChange} />
              <button
                type="button"
                className={
                  'secondary filter-toggle' + (filtersOpen || menuFilterCount ? ' active' : '')
                }
                aria-expanded={filtersOpen}
                onClick={() => setFiltersOpen(o => !o)}
              >
                Filters{menuFilterCount ? ` (${menuFilterCount})` : ''}
              </button>
            </div>

            {filtersOpen && (
              <FilterPanel
                showRating={false}
                minRating={minRating}
                minPrice={minPrice}
                maxPrice={maxPrice}
                onApply={applyFilters}
                onReset={resetPanelFilters}
                onClose={() => setFiltersOpen(false)}
              />
            )}

            <AllergenFilter
              options={allergenOptions}
              selected={excludedAllergens}
              onToggle={toggleAllergen}
              onClear={clearAllergens}
            />

            <ActiveFiltersBar
              showRating={false}
              diet={browseDiet}
              minRating={minRating}
              minPrice={minPrice}
              maxPrice={maxPrice}
              excludedAllergens={excludedAllergens}
              onClearDiet={() => handleDietChange('all')}
              onClearRating={clearRatingFilter}
              onClearPrice={clearPriceFilter}
              onRemoveAllergen={toggleAllergen}
              onResetAll={resetAllFilters}
            />

            {excludedAllergens.length > 0 && (hiddenUnknownCount > 0 || hiddenConflictCount > 0) && (
              <aside className="filter-explanation" role="status">
                {hiddenUnknownCount > 0 && (
                  <span>
                    {hiddenUnknownCount} {hiddenUnknownCount === 1 ? 'dish' : 'dishes'} hidden because allergen data is unknown and cannot be checked against your exclusions.{' '}
                  </span>
                )}
                {hiddenConflictCount > 0 && (
                  <span>
                    {hiddenConflictCount} {hiddenConflictCount === 1 ? 'dish' : 'dishes'} hidden because {hiddenConflictCount === 1 ? 'it contains' : 'they contain'} excluded allergens.
                  </span>
                )}
              </aside>
            )}

            <div className="cards">
              {visibleMenu.map(d => {
                const listed = normalizeAllergens(d.allergens);
                return (
                  <article key={did(d)}>
                    <div className="dish-tags">
                      <span className="eyebrow">
                        {dietLabel(d.veg_type || d.diet || d.diet_type || 'MENU')}
                      </span>
                      {d.jain_friendly && <span className="tag-jain">Jain</span>}
                    </div>
                    <h3>{dishName(d)}</h3>
                    <strong>{money(d.price)}</strong>
                    <small>
                      Allergens:{' '}
                      {listed.length ? listed.map(label).join(', ') : 'Unknown'}
                    </small>

                    <div className="inline">
                      <button className="secondary" onClick={() => Detail(d)}>
                        View details
                      </button>
                      <button disabled={busy} onClick={() => changeDish(d)}>
                        Add to cart
                      </button>
                    </div>

                    {menuErrors[did(d)] && (
                      <aside role="alert">{menuErrors[did(d)]}</aside>
                    )}
                  </article>
                );
              })}
            </div>

            {!visibleMenu.length && !busy && (
              <div className="empty-state">
                <p>
                  No dishes match your current filters.
                  {hiddenUnknownCount > 0
                    ? ` ${hiddenUnknownCount} dish(es) were hidden due to unknown allergen data.`
                    : ''}
                </p>
                <div className="inline">
                  <button type="button" className="secondary" onClick={resetAllFilters}>
                    Reset all filters
                  </button>
                  {excludedAllergens.length > 0 && (
                    <button type="button" className="link" onClick={clearAllergens}>
                      Clear allergen exclusions
                    </button>
                  )}
                </div>
              </div>
            )}

            <button onClick={() => nav('Cart')}>View cart</button>

            {detail && (() => {
              const detailAllergens = normalizeAllergens(detail.allergens);
              return (
                <Dialog title={dishName(detail)} onClose={() => Detail(null)}>
                  <p>{detail.description || 'No description available.'}</p>
                  <p>Price: {money(detail.price)}</p>
                  <p>
                    Diet: {dietLabel(detail.veg_type || detail.diet || detail.diet_type || 'Not provided')}
                    {detail.jain_friendly ? ' (Jain-friendly)' : ''}
                  </p>
                  <p>Rating: {detail.rating ?? 'Not provided'}</p>
                  <p>
                    Listed allergens:{' '}
                    {detailAllergens.length
                      ? detailAllergens.map(label).join(', ')
                      : 'Unknown'}
                  </p>
                  <p>
                    Confirm allergy safety and cross-contact with the restaurant
                    before ordering.
                  </p>
                  <button onClick={() => Detail(null)}>Close details</button>
                </Dialog>
              );
            })()}
          </>
        )}

        {page === 'Genie' && (
          <section className="chat">
            <div className="eyebrow">AI FOOD ASSISTANT</div>
            <h1>Ask Genie</h1>
            <p>Find meals by diet, budget or craving. Review your cart before ordering.</p>

            <div className="messages" ref={messagesRef} aria-live="polite">
              {!messages.length && <p>Try: “Find vegetarian dinner options under ₹500.”</p>}
              {messages.map((m, i) => (
                <div key={i} className={'bubble ' + m.role}>
                  <small>{m.role === 'user' ? 'You' : 'Genie'}</small>
                  <div>{m.content}</div>
                </div>
              ))}
              {busy && <small>Genie is working…</small>}
            </div>

            <form className="chat-form" onSubmit={send}>
              <input
                aria-label="Message Genie"
                placeholder="Ask about food…"
                required
                maxLength={4000}
                value={message}
                onChange={e => Me(e.target.value)}
              />
              <button disabled={busy}>Send</button>
            </form>

            <button className="link" onClick={() => nav('Cart')}>
              Review cart →
            </button>
          </section>
        )}

        {page === 'Cart' && (
          <section className="sheet">
            <h1>Your cart</h1>

            {(!!cart.items?.length || excludedAllergens.length > 0) && (
              <AllergenFilter
                options={allergenOptions}
                selected={excludedAllergens}
                onToggle={toggleAllergen}
                onClear={clearAllergens}
                compact
              />
            )}

            {flaggedCartItems.length > 0 && (
              <aside role="alert">
                <strong>Allergen check:</strong> {flaggedCartItems.length}{' '}
                {flaggedCartItems.length === 1 ? 'item in your cart conflicts' : 'items in your cart conflict'}{' '}
                with your active allergen exclusions or {flaggedCartItems.length === 1 ? 'has' : 'have'}{' '}
                unknown allergen data. Remove flagged items or change your exclusions before confirming checkout.
              </aside>
            )}

            {cartChecks.map(({ item: i, check }) => (
              <div className="line cart-line" key={i.dish_id}>
                <div className="cart-line-main">
                  <div>
                    <strong>{dishName(i)}</strong>
                    <p>{money(i.unit_price)} each</p>
                    <small>
                      Allergens:{' '}
                      {check.listed.length
                        ? check.listed.map(label).join(', ')
                        : 'Unknown'}
                    </small>
                  </div>
                  <div className="inline">
                    <button
                      aria-label={`Decrease ${dishName(i)} quantity`}
                      disabled={busy}
                      onClick={() => adjust(i, i.quantity - 1)}
                    >
                      −
                    </button>
                    <span>{i.quantity}</span>
                    <button
                      aria-label={`Increase ${dishName(i)} quantity`}
                      disabled={busy}
                      onClick={() => adjust(i, i.quantity + 1)}
                    >
                      +
                    </button>
                  </div>
                </div>

                {check.status === 'conflict' && (
                  <aside className="cart-item-flag" role="alert">
                    <span>
                      Contains excluded allergen(s):{' '}
                      {check.conflicts.map(label).join(', ')}.
                    </span>
                    <button
                      type="button"
                      className="secondary"
                      disabled={busy}
                      onClick={() => adjust(i, 0)}
                    >
                      Remove item
                    </button>
                  </aside>
                )}

                {check.status === 'unknown' && (
                  <aside className="cart-item-flag" role="alert">
                    <span>
                      Allergen data is unknown and cannot be checked against your exclusions.
                    </span>
                    <button
                      type="button"
                      className="secondary"
                      disabled={busy}
                      onClick={() => adjust(i, 0)}
                    >
                      Remove item
                    </button>
                  </aside>
                )}
              </div>
            ))}

            {!!cart.items?.length && <p>Use − at quantity 1 to remove an item.</p>}
            <h2>Total {money(cart.total)}</h2>

            {!cart.items?.length ? (
              <button onClick={() => nav('Explore')}>Explore food</button>
            ) : (
              <div className="inline">
                {!preview && (
                  <button disabled={busy} onClick={checkout}>Preview order</button>
                )}
                {resolvedCartRestaurantId && (
                  <button
                    type="button"
                    className="secondary"
                    disabled={busy}
                    onClick={addMoreItems}
                  >
                    Add more items
                  </button>
                )}
              </div>
            )}

            {preview && (
              <div className="review">
                <h2>Review order</h2>
                {flaggedCartItems.length > 0 && (
                  <aside role="alert">
                    Review warning: {flaggedCartItems.length} item(s) conflict with your current allergen exclusions or have unknown allergen data. You can go back to remove items or adjust your exclusions above before placing the order.
                  </aside>
                )}
                <OrderSummary data={preview} />

                {Number(preview.total) > 2000 && (
                  <label className="check">
                    <input
                      type="checkbox"
                      checked={approved}
                      onChange={e => Ap(e.target.checked)}
                    />
                    I confirm this high-value order of {money(preview.total)}.
                  </label>
                )}

                <div className="inline">
                  <button
                    disabled={busy || (Number(preview.total) > 2000 && !approved)}
                    onClick={place}
                  >
                    Confirm and place order
                  </button>
                  <button className="secondary" onClick={() => V(null)}>Back</button>
                </div>
              </div>
            )}
          </section>
        )}

        {page === 'History' && (
          <section className="sheet">
            <h1>Order history</h1>
            <button className="secondary" disabled={busy} onClick={() => run(loadHistory)}>
              Refresh history
            </button>

            {!history.length && !busy && <p>No previous orders yet.</p>}

            {history.map(o => (
              <div className="review" key={oid(o)}>
                <h2>Order #{oid(o)}</h2>
                <p className="order-restaurant">{orderRestaurantName(o)}</p>
                <p>{date(o.created_at)} · {label(o.status)}</p>
                <OrderSummary data={o} />
                <button className="secondary" disabled={busy} onClick={() => openTrack(oid(o))}>
                  View order details
                </button>
              </div>
            ))}
          </section>
        )}

        {page === 'Track' && (
          <section className="sheet">
            <h1>Order details</h1>

            {order ? (
              <div className="review">
                <h2>Order #{oid(order)}</h2>
                <p className="order-restaurant">{orderRestaurantName(order)}</p>
                <p>{date(order.created_at)}</p>
                <p className="status">Status: {label(order.status)}</p>
                <OrderTimeline status={order.status} />
                <OrderSummary data={order} />

                <div className="inline">
                  <button className="secondary" disabled={busy} onClick={() => track()}>
                    Refresh status
                  </button>
                  {['PLACED', 'ACCEPTED'].includes(status(order)) && (
                    <button className="secondary" disabled={busy} onClick={() => CancelOpen(true)}>
                      Cancel order
                    </button>
                  )}
                  <button className="link" onClick={openHistory}>Order history</button>
                </div>
              </div>
            ) : (
              <p>No order selected.</p>
            )}

            {cancelOpen && order && (
              <Dialog
                title="Cancel this order?"
                onClose={() => {
                  CancelOpen(false);
                  E('');
                }}
              >
                <p>Cancel order #{oid(order)}?</p>
                {error && <aside role="alert">{error}</aside>}
                <div className="inline">
                  <button className="secondary" disabled={busy} onClick={() => CancelOpen(false)}>
                    Keep order
                  </button>
                  <button disabled={busy} onClick={() => track(true)}>Cancel order</button>
                </div>
              </Dialog>
            )}
          </section>
        )}

        {page === 'Profile' && (
          <section className="sheet">
            <h1>My profile</h1>

            {!profile ? (
              <p>Loading profile…</p>
            ) : editing ? (
              <form className="profile-form" onSubmit={saveProfile}>
                {preferenceFields()}
                <div className="inline">
                  <button disabled={busy}>Save changes</button>
                  <button
                    type="button"
                    className="secondary"
                    onClick={() => {
                      Edit(false);
                      E('');
                    }}
                  >
                    Cancel
                  </button>
                </div>
              </form>
            ) : (
              <>
                <div className="profile-info">
                  <p>Email: {profile.email}</p>
                  <p>City: {profile.city || 'Not set'}</p>
                  <p>Address: {profile.address || 'Not set'}</p>
                </div>
                <button onClick={startEdit}>Edit profile</button>
              </>
            )}

            <div className="profile-links">
              <button className="secondary" onClick={() => nav('Help')}>Help centre</button>
              <button className="secondary" onClick={() => nav('Contact')}>Contact support</button>
              <button className="link" onClick={() => clearSession()}>Sign out</button>
            </div>
          </section>
        )}

        {(page === 'Help' || page === 'Contact') && (
          <section className="sheet">
            <button className="link" onClick={() => nav('Profile')}>← Profile</button>
            <h1>{page === 'Help' ? 'Help centre' : 'Contact support'}</h1>

            {page === 'Help' ? (
              <>
                {[
                  ['How do I order?', 'Explore a menu, add items, then preview and confirm in Cart.'],
                  ['How do I change my cart?', 'Use + or − to change quantity. At one, − removes the item.'],
                  ['How do I track or cancel?', 'Use the active order bar or open History. Cancel if available.'],
                  ['How do I update my profile?', 'Open Profile and select Edit profile.'],
                  ['How do diet and allergen filters work?', 'Choose diet, rating, price, and allergen filters directly while browsing Home and menus. Clearing allergen exclusions does not mean dishes are allergen-free.'],
                  ['Why was a dish rejected?', 'The restaurant may be closed, or your cart may already contain items from another restaurant.'],
                ].map(([q, a]) => (
                  <details key={q}>
                    <summary>{q}</summary>
                    <p>{a}</p>
                  </details>
                ))}
              </>
            ) : (
              <p>
                For an order issue, note your order ID and status from History.
                A support contact channel has not been configured yet.
              </p>
            )}
          </section>
        )}
      </main>

      {active && (
        <div className="active-order-bar" aria-label="Active order">
          <div>
            <strong>
              {activeOrders.length > 1
                ? `${activeOrders.length} active orders`
                : `Order #${oid(active)}`}
            </strong>
            <span>{label(active.status)}</span>
          </div>
          <button
            disabled={busy}
            onClick={() =>
              activeOrders.length > 1 ? openHistory() : openTrack(oid(active))
            }
          >
            {activeOrders.length > 1 ? 'View orders' : 'Track order →'}
          </button>
        </div>
      )}
    </>
  );
}