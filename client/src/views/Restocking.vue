<template>
  <div class="restocking">
    <div class="page-header">
      <h2>{{ t('restocking.title') }}</h2>
      <p>{{ t('restocking.description') }}</p>
    </div>

    <div class="card">
      <div class="budget-row">
        <label for="budget">{{ t('restocking.budget') }}</label>
        <input id="budget" type="range" min="0" max="100000" step="500" v-model.number="budget" @change="loadRecommendations" />
        <strong>{{ currencySymbol }}{{ budget.toLocaleString() }}</strong>
      </div>
    </div>

    <div v-if="loading" class="loading">{{ t('common.loading') }}</div>
    <div v-else-if="error" class="error">{{ error }}</div>
    <div v-else class="card">
      <div v-if="success" class="success-msg">{{ success }}</div>
      <div v-if="orderError" class="error">{{ orderError }}</div>

      <div v-if="rows.length === 0" class="empty">{{ t('restocking.noRecommendations') }}</div>
      <template v-else>
        <div class="table-container">
          <table>
            <thead>
              <tr>
                <th></th>
                <th>{{ t('restocking.table.sku') }}</th>
                <th>{{ t('restocking.table.name') }}</th>
                <th>{{ t('restocking.table.shortfall') }}</th>
                <th>{{ t('restocking.table.quantity') }}</th>
                <th>{{ t('restocking.table.unitCost') }}</th>
                <th>{{ t('restocking.table.lineTotal') }}</th>
                <th>{{ t('restocking.table.leadTime') }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="row in rows" :key="row.sku">
                <td><input type="checkbox" v-model="row.selected" /></td>
                <td><strong>{{ row.sku }}</strong></td>
                <td>{{ row.name }}</td>
                <td>{{ row.shortfall }}</td>
                <td>
                  <input class="qty" type="number" min="1" :max="row.shortfall" step="1" v-model.number="row.qty" />
                </td>
                <td>{{ currencySymbol }}{{ row.unit_cost.toLocaleString() }}</td>
                <td>{{ currencySymbol }}{{ lineTotal(row).toLocaleString() }}</td>
                <td>{{ row.lead_time_days }}</td>
              </tr>
            </tbody>
          </table>
        </div>

        <div class="summary">
          <span>{{ t('restocking.selectedTotal') }}: <strong>{{ currencySymbol }}{{ selectedTotal.toLocaleString() }}</strong></span>
          <span :class="{ over: remaining < 0 }">{{ t('restocking.remaining') }}: <strong>{{ currencySymbol }}{{ remaining.toLocaleString() }}</strong></span>
          <button class="btn-primary" :disabled="!canSubmit" @click="placeOrder">{{ t('restocking.placeOrder') }}</button>
        </div>
      </template>
    </div>
  </div>
</template>

<script>
import { ref, computed, onMounted } from 'vue'
import { api } from '../api'
import { useI18n } from '../composables/useI18n'

export default {
  name: 'Restocking',
  setup() {
    const { t, currentCurrency } = useI18n()
    const currencySymbol = computed(() => (currentCurrency.value === 'JPY' ? '¥' : '$'))

    const budget = ref(10000)
    const rows = ref([]) // recommendations plus editable selected/qty
    const loading = ref(true)
    const error = ref(null)
    const orderError = ref(null)
    const success = ref(null)

    const lineTotal = (row) => (Number(row.qty) || 0) * row.unit_cost
    const isValidQty = (row) => Number.isInteger(row.qty) && row.qty >= 1 && row.qty <= row.shortfall

    const selectedRows = computed(() => rows.value.filter(r => r.selected))
    const selectedTotal = computed(() => selectedRows.value.reduce((sum, r) => sum + lineTotal(r), 0))
    const remaining = computed(() => budget.value - selectedTotal.value)
    const canSubmit = computed(() =>
      selectedRows.value.length > 0 &&
      selectedRows.value.every(isValidQty) &&
      selectedTotal.value <= budget.value
    )

    const loadRecommendations = async () => {
      try {
        loading.value = true
        error.value = null
        const res = await api.getRestockRecommendations(budget.value)
        rows.value = res.items.map(i => ({ ...i, selected: true, qty: i.recommended_qty }))
      } catch (err) {
        error.value = 'Failed to load recommendations: ' + err.message
      } finally {
        loading.value = false
      }
    }

    const placeOrder = async () => {
      orderError.value = null
      success.value = null
      try {
        const order = await api.submitRestockOrder({
          items: selectedRows.value.map(r => ({ sku: r.sku, quantity: r.qty })),
          budget: budget.value
        })
        await loadRecommendations()
        success.value = t('restocking.orderPlaced', { number: order.order_number })
      } catch (err) {
        orderError.value = err.response?.data?.detail || err.message
      }
    }

    onMounted(loadRecommendations)

    return {
      t, currencySymbol, budget, rows, loading, error, orderError, success,
      lineTotal, selectedTotal, remaining, canSubmit, loadRecommendations, placeOrder
    }
  }
}
</script>

<style scoped>
.budget-row {
  display: flex;
  align-items: center;
  gap: 1rem;
  padding: 1rem;
  color: #0f172a;
}

.budget-row input[type='range'] {
  flex: 1;
}

.qty {
  width: 80px;
  padding: 0.25rem 0.5rem;
  border: 1px solid #e2e8f0;
  border-radius: 4px;
}

.summary {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 1.5rem;
  padding: 1rem;
  color: #64748b;
}

.summary strong {
  color: #0f172a;
}

.over strong {
  color: #dc2626;
}

.btn-primary {
  background: #0f172a;
  color: white;
  border: none;
  border-radius: 6px;
  padding: 0.5rem 1rem;
  cursor: pointer;
}

.btn-primary:disabled {
  background: #cbd5e1;
  cursor: not-allowed;
}

.success-msg {
  margin: 1rem;
  padding: 0.75rem 1rem;
  background: #f0fdf4;
  color: #166534;
  border-radius: 6px;
}

.empty {
  padding: 1.5rem;
  color: #64748b;
  text-align: center;
}
</style>
