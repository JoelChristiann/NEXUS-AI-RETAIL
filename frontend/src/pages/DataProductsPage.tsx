import { useEffect, useState, type FormEvent } from 'react'
import { AlertCircle, ArrowRight, CheckCircle2, FileSpreadsheet, LoaderCircle, Package, Pencil, Plus, Search, Trash2, X } from 'lucide-react'
import { api, formatCurrency, formatFileSize, formatNumber } from '../services/api'
import type { Dataset, Product, ProductInput, ProductStatus } from '../types/api'

interface DataProductsPageProps {
  datasets: Dataset[]
  loading: boolean
  onDatasetsChanged: () => void
  onOpenWorkspace: () => void
}

type Notice = { type: 'success' | 'error'; message: string } | null

export default function DataProductsPage({ datasets, loading, onDatasetsChanged, onOpenWorkspace }: DataProductsPageProps) {
  const [notice, setNotice] = useState<Notice>(null)
  const report = (type: 'success' | 'error', message: string) => setNotice({ type, message })

  return (
    <div className="content-stack">
      {notice && (
        <div className={`alert-banner ${notice.type}`}>
          <span>{notice.type === 'error' ? <AlertCircle size={17} /> : <CheckCircle2 size={17} />}</span>
          <p>{notice.message}</p>
          <button className="icon-button" onClick={() => setNotice(null)} aria-label="Tutup notifikasi"><X size={16} /></button>
        </div>
      )}

      <DatasetsSection
        datasets={datasets}
        loading={loading}
        onChanged={onDatasetsChanged}
        onOpenWorkspace={onOpenWorkspace}
        report={report}
      />
      <ProductsSection report={report} />
    </div>
  )
}

function DatasetsSection({
  datasets, loading, onChanged, onOpenWorkspace, report,
}: {
  datasets: Dataset[]
  loading: boolean
  onChanged: () => void
  onOpenWorkspace: () => void
  report: (type: 'success' | 'error', message: string) => void
}) {
  const [editingId, setEditingId] = useState<string | null>(null)
  const [draftName, setDraftName] = useState('')
  const [busyId, setBusyId] = useState<string | null>(null)

  const saveName = async (dataset: Dataset) => {
    if (draftName.trim().length === 0) {
      report('error', 'Nama dataset tidak boleh kosong.')
      return
    }
    setBusyId(dataset.id)
    try {
      await api.renameDataset(dataset.id, draftName.trim())
      setEditingId(null)
      report('success', 'Nama dataset berhasil diubah.')
      onChanged()
    } catch (err) {
      report('error', err instanceof Error ? err.message : 'Gagal mengubah nama dataset.')
    } finally {
      setBusyId(null)
    }
  }

  const removeDataset = async (dataset: Dataset) => {
    if (!window.confirm(`Hapus dataset "${dataset.filename}"? File dan hasil analisisnya ikut terhapus.`)) return
    setBusyId(dataset.id)
    try {
      await api.deleteDataset(dataset.id)
      report('success', 'Dataset berhasil dihapus.')
      onChanged()
    } catch (err) {
      report('error', err instanceof Error ? err.message : 'Gagal menghapus dataset.')
    } finally {
      setBusyId(null)
    }
  }

  return (
    <section className="panel">
      <div className="panel-heading">
        <div>
          <div className="eyebrow">DATA LIBRARY</div>
          <h3>Dataset penjualan</h3>
          <p>Ubah nama atau hapus dataset yang sudah diunggah.</p>
        </div>
        <button className="button button-primary" onClick={onOpenWorkspace}><Plus size={16} /> Unggah dataset</button>
      </div>

      {loading ? (
        <div className="empty-inline">Memuat dataset...</div>
      ) : datasets.length === 0 ? (
        <div className="empty-state">
          <div className="empty-icon"><FileSpreadsheet size={22} /></div>
          <strong>Belum ada dataset</strong>
          <p>Unggah file CSV atau XLSX untuk membuat dataset pertama.</p>
          <button className="button button-outline" onClick={onOpenWorkspace}>Buka AI Workspace <ArrowRight size={14} /></button>
        </div>
      ) : (
        <div className="table-wrap">
          <table className="crud-table">
            <thead>
              <tr><th>Nama file</th><th>Ukuran</th><th>Baris</th><th>Status</th><th className="actions-col">Aksi</th></tr>
            </thead>
            <tbody>
              {datasets.map((dataset) => (
                <tr key={dataset.id}>
                  <td>
                    {editingId === dataset.id ? (
                      <input
                        className="text-input inline-input"
                        value={draftName}
                        maxLength={200}
                        autoFocus
                        onChange={(e) => setDraftName(e.target.value)}
                        onKeyDown={(e) => { if (e.key === 'Enter') void saveName(dataset); if (e.key === 'Escape') setEditingId(null) }}
                      />
                    ) : (
                      <strong className="cell-title">{dataset.filename}</strong>
                    )}
                  </td>
                  <td>{formatFileSize(dataset.file_size)}</td>
                  <td>{formatNumber(dataset.row_count)}</td>
                  <td><span className={`status-badge ${dataset.status}`}>{dataset.status.replace('_', ' ')}</span></td>
                  <td className="actions-col">
                    {editingId === dataset.id ? (
                      <div className="row-actions">
                        <button className="button button-primary small" disabled={busyId === dataset.id} onClick={() => void saveName(dataset)}>
                          {busyId === dataset.id ? <LoaderCircle className="spin" size={14} /> : 'Simpan'}
                        </button>
                        <button className="button button-outline small" onClick={() => setEditingId(null)}>Batal</button>
                      </div>
                    ) : (
                      <div className="row-actions">
                        <button className="icon-action" aria-label="Ubah nama" title="Ubah nama" onClick={() => { setEditingId(dataset.id); setDraftName(dataset.filename) }}><Pencil size={15} /></button>
                        <button className="icon-action danger" aria-label="Hapus dataset" title="Hapus" disabled={busyId === dataset.id} onClick={() => void removeDataset(dataset)}><Trash2 size={15} /></button>
                      </div>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}

function ProductsSection({ report }: { report: (type: 'success' | 'error', message: string) => void }) {
  const [products, setProducts] = useState<Product[]>([])
  const [query, setQuery] = useState('')
  const [loading, setLoading] = useState(true)
  const [modal, setModal] = useState<{ product: Product | null } | null>(null)

  const loadProducts = async (search: string) => {
    try {
      const result = await api.listProducts(search)
      setProducts(result.items)
    } catch (err) {
      report('error', err instanceof Error ? err.message : 'Gagal memuat produk.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    const timer = window.setTimeout(() => { void loadProducts(query) }, 250)
    return () => window.clearTimeout(timer)
    // report berubah setiap render, tetapi cukup memuat ulang saat kata kunci berubah.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [query])

  const removeProduct = async (product: Product) => {
    if (!window.confirm(`Hapus produk "${product.name}"?`)) return
    try {
      await api.deleteProduct(product.id)
      report('success', 'Produk berhasil dihapus.')
      void loadProducts(query)
    } catch (err) {
      report('error', err instanceof Error ? err.message : 'Gagal menghapus produk.')
    }
  }

  return (
    <section className="panel">
      <div className="panel-heading">
        <div>
          <div className="eyebrow">PRODUCT CATALOG</div>
          <h3>Katalog produk</h3>
          <p>Daftar produk yang dijual. Gunakan nama yang sama dengan kolom product_name di dataset.</p>
        </div>
        <button className="button button-primary" onClick={() => setModal({ product: null })}><Plus size={16} /> Tambah produk</button>
      </div>

      <div className="search-box">
        <Search size={15} />
        <input
          className="text-input"
          placeholder="Cari nama, SKU, atau kategori"
          value={query}
          maxLength={80}
          onChange={(e) => setQuery(e.target.value)}
        />
      </div>

      {loading ? (
        <div className="empty-inline">Memuat produk...</div>
      ) : products.length === 0 ? (
        <div className="empty-state">
          <div className="empty-icon"><Package size={22} /></div>
          <strong>{query ? 'Produk tidak ditemukan' : 'Katalog masih kosong'}</strong>
          <p>{query ? 'Coba kata kunci lain.' : 'Tambahkan produk pertama Anda untuk mulai membangun katalog.'}</p>
        </div>
      ) : (
        <div className="table-wrap">
          <table className="crud-table">
            <thead>
              <tr><th>Nama produk</th><th>SKU</th><th>Kategori</th><th>Harga satuan</th><th>Stok</th><th className="actions-col">Aksi</th></tr>
            </thead>
            <tbody>
              {products.map((product) => (
                <tr key={product.id}>
                  <td><strong className="cell-title">{product.name}</strong></td>
                  <td>{product.sku ?? '—'}</td>
                  <td>{product.category ?? '—'}</td>
                  <td>{formatCurrency(product.unit_price)}</td>
                  <td>
                    <div className="stock-cell">
                      <span>{formatNumber(product.stock)}</span>
                      <small>min {formatNumber(product.reorder_level)}</small>
                      {product.is_low_stock && <span className="risk-badge high">Perlu diisi ulang</span>}
                      {product.status === 'inactive' && <span className="status-badge">Nonaktif</span>}
                    </div>
                  </td>
                  <td className="actions-col">
                    <div className="row-actions">
                      <button className="icon-action" aria-label="Ubah produk" title="Ubah" onClick={() => setModal({ product })}><Pencil size={15} /></button>
                      <button className="icon-action danger" aria-label="Hapus produk" title="Hapus" onClick={() => void removeProduct(product)}><Trash2 size={15} /></button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {modal && (
        <ProductModal
          product={modal.product}
          onClose={() => setModal(null)}
          onSaved={(message) => {
            setModal(null)
            report('success', message)
            void loadProducts(query)
          }}
          onError={(message) => report('error', message)}
        />
      )}
    </section>
  )
}

function ProductModal({
  product, onClose, onSaved, onError,
}: {
  product: Product | null
  onClose: () => void
  onSaved: (message: string) => void
  onError: (message: string) => void
}) {
  const [name, setName] = useState(product?.name ?? '')
  const [sku, setSku] = useState(product?.sku ?? '')
  const [category, setCategory] = useState(product?.category ?? '')
  const [unitPrice, setUnitPrice] = useState(product ? String(product.unit_price) : '')
  const [costPrice, setCostPrice] = useState(product ? String(product.cost_price) : '0')
  const [stock, setStock] = useState(product ? String(product.stock) : '0')
  const [reorderLevel, setReorderLevel] = useState(product ? String(product.reorder_level) : '0')
  const [status, setStatus] = useState<ProductStatus>(product?.status ?? 'active')
  const [busy, setBusy] = useState(false)
  const [formError, setFormError] = useState('')

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setFormError('')
    const price = Number(unitPrice)
    const cost = Number(costPrice)
    if (name.trim().length < 2) return setFormError('Nama produk minimal 2 karakter.')
    if (unitPrice.trim() === '' || Number.isNaN(price) || price < 0) return setFormError('Harga satuan harus berupa angka 0 atau lebih.')
    if (Number.isNaN(cost) || cost < 0 || cost > price) return setFormError('Harga modal harus 0 atau lebih dan tidak boleh melebihi harga jual.')
    const stockValue = Number(stock)
    const reorderValue = Number(reorderLevel)
    if (!Number.isInteger(stockValue) || stockValue < 0) return setFormError('Stok harus berupa bilangan bulat 0 atau lebih.')
    if (!Number.isInteger(reorderValue) || reorderValue < 0) return setFormError('Batas reorder harus berupa bilangan bulat 0 atau lebih.')

    const payload: ProductInput = {
      name: name.trim(),
      sku: sku.trim() || null,
      category: category.trim() || null,
      unit_price: price,
      cost_price: cost,
      stock: stockValue,
      reorder_level: reorderValue,
      status,
    }
    setBusy(true)
    try {
      if (product) {
        await api.updateProduct(product.id, payload)
        onSaved('Produk berhasil diperbarui.')
      } else {
        await api.createProduct(payload)
        onSaved('Produk berhasil ditambahkan.')
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Gagal menyimpan produk.'
      setFormError(message)
      onError(message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="modal-overlay" role="dialog" aria-modal="true" aria-labelledby="product-modal-title" onClick={onClose}>
      <div className="modal-card" onClick={(e) => e.stopPropagation()}>
        <div className="modal-head">
          <h3 id="product-modal-title">{product ? 'Ubah produk' : 'Tambah produk'}</h3>
          <button className="icon-button" onClick={onClose} aria-label="Tutup"><X size={17} /></button>
        </div>
        {formError && <div className="alert-banner error auth-alert"><span><AlertCircle size={16} /></span><p>{formError}</p></div>}
        <form className="auth-form" onSubmit={submit}>
          <label className="field-group">
            <span>Nama produk <i className="required-mark">*</i></span>
            <input className="text-input" value={name} maxLength={160} onChange={(e) => setName(e.target.value)} required />
          </label>
          <div className="form-two-col">
            <label className="field-group">
              <span>SKU</span>
              <input className="text-input" value={sku} maxLength={64} onChange={(e) => setSku(e.target.value)} />
            </label>
            <label className="field-group">
              <span>Kategori</span>
              <input className="text-input" value={category} maxLength={80} onChange={(e) => setCategory(e.target.value)} />
            </label>
          </div>
          <div className="form-two-col">
            <label className="field-group">
              <span>Harga satuan (Rp) <i className="required-mark">*</i></span>
              <input className="text-input" type="number" min={0} step="any" value={unitPrice} onChange={(e) => setUnitPrice(e.target.value)} required />
            </label>
            <label className="field-group">
              <span>Harga modal (Rp)</span>
              <input className="text-input" type="number" min={0} step="any" value={costPrice} onChange={(e) => setCostPrice(e.target.value)} />
            </label>
          </div>
          <div className="form-two-col">
            <label className="field-group">
              <span>Stok saat ini</span>
              <input className="text-input" type="number" min={0} step={1} value={stock} onChange={(e) => setStock(e.target.value)} />
            </label>
          </div>
          <div className="form-two-col">
            <label className="field-group">
              <span>Batas reorder</span>
              <input className="text-input" type="number" min={0} step={1} value={reorderLevel} onChange={(e) => setReorderLevel(e.target.value)} />
              <small className="field-hint">Stok sama dengan atau di bawah angka ini dianggap perlu diisi ulang.</small>
            </label>
            <label className="field-group">
              <span>Status</span>
              <select className="text-input" value={status} onChange={(e) => setStatus(e.target.value as ProductStatus)}>
                <option value="active">Aktif</option>
                <option value="inactive">Nonaktif</option>
              </select>
            </label>
          </div>
          <div className="modal-actions">
            <button type="button" className="button button-outline" onClick={onClose}>Batal</button>
            <button type="submit" className="button button-primary" disabled={busy}>
              {busy ? <LoaderCircle className="spin" size={15} /> : null}
              {busy ? 'Menyimpan...' : 'Simpan'}
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}
