export const ACCESS_STORAGE_KEY='smegrow_access_profile';

export const ROUTE_ACCESS={
  '/dashboard':null,
  '/my-account':null,
  '/learn':null,
  '/help':null,
  '/analytics':['ANALYTICS_READ'],
  '/sales':['SALES_DOCUMENTS_READ'],
  '/sales/new':['SALES_DOCUMENTS_CREATE'],
  '/sales/document':['SALES_DOCUMENTS_READ'],
  '/inventory':['INVENTORIES_READ'],
  '/suppliers':['SUPPLIERS_READ'],
  '/customers':['CUSTOMERS_READ','CRM_READ'],
  '/expenses':['EXPENSES_READ'],
  '/finance':['FINANCIAL_TRANSACTIONS_READ'],
  '/accounting':['ACCOUNTING_READ'],
  '/tax':['TAXES_READ','TAX_ENGINE_READ'],
  '/assets':['ASSETS_READ'],
  '/ai':['AI_INSIGHTS_READ','ANALYTICS_READ'],
  '/reports':['REPORTS_READ'],
  '/business-admin':['BUSINESS_ADMIN_READ'],
  '/notifications':['NOTIFICATIONS_READ'],
  '/settings':['BACKUP_CREATE','BUSINESS_UPDATE'],
  '/subscription':['SUBSCRIPTIONS_READ'],
};

export function normalizeAccess(payload={}){
  const root=payload?.data??payload??{};
  const access=root.access??root;
  const role=String(access.role||root.role||'').toUpperCase();
  const permissions=Array.isArray(access.effective_permissions)
    ? access.effective_permissions.map(x=>String(x).toUpperCase())
    : Array.isArray(access.permissions) ? access.permissions.map(x=>String(x).toUpperCase()) : [];
  return {role,permissions,fullAccess:role==='OWNER'||role==='ADMIN'};
}

export function storeAccess(profile){
  try{sessionStorage.setItem(ACCESS_STORAGE_KEY,JSON.stringify(profile||{}));}catch{}
}
export function readAccess(){
  try{return JSON.parse(sessionStorage.getItem(ACCESS_STORAGE_KEY)||'null');}catch{return null}
}
export function clearAccess(){try{sessionStorage.removeItem(ACCESS_STORAGE_KEY);}catch{}}
export function hasPermission(profile,permission){
  if(!permission) return true;
  if(profile?.fullAccess) return true;
  return new Set(profile?.permissions||[]).has(String(permission).toUpperCase());
}
export function hasAnyPermission(profile,permissions=[]){
  if(!permissions?.length) return true;
  return profile?.fullAccess || permissions.some(p=>hasPermission(profile,p));
}
export function canOpenRoute(profile,path){
  const required=ROUTE_ACCESS[path];
  return required===undefined ? true : hasAnyPermission(profile,required||[]);
}
