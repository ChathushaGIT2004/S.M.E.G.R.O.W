const ACTION_OVERRIDES = [
  ['reports','POST',/^\/api\/reports\/(?:generate|preview|export\/(?:pdf|xlsx|csv))$/,'READ'],
  ['reports','POST',/^\/api\/reports\/templates\/\d+\/run$/,'READ'],
  ['reports','PATCH',/^\/api\/reports\/templates\/\d+$/,'CREATE'],
  ['reports','DELETE',/^\/api\/reports\/templates\/\d+$/,'CREATE'],
  ['hr','GET',/^\/api\/hr\/config$/,'CONFIG_READ'],
  ['hr','GET',/^\/api\/hr\/employees\/me$/,'EMPLOYEES_SELF_READ'],
  ['hr','GET',/^\/api\/hr\/employees(?:\/\d+)?$/,'EMPLOYEES_READ'],
  ['hr','POST',/^\/api\/hr\/employees$/,'EMPLOYEES_CREATE'],
  ['hr','PATCH',/^\/api\/hr\/employees\/\d+(?:\/.*)?$/,'EMPLOYEES_UPDATE'],
  ['hr','POST',/^\/api\/hr\/employees\/\d+\/(?:resign|deactivate|reactivate)$/,'EMPLOYEES_UPDATE'],
  ['hr','GET',/^\/api\/hr\/requests(?:\/\d+)?$/,'REQUESTS_READ'],
  ['hr','POST',/^\/api\/hr\/requests$/,'REQUESTS_CREATE'],
  ['hr','PATCH',/^\/api\/hr\/requests\/\d+$/,'REQUESTS_UPDATE'],
  ['hr','DELETE',/^\/api\/hr\/requests\/\d+$/,'REQUESTS_DELETE'],
  ['hr','POST',/^\/api\/hr\/requests\/\d+\/(?:approve|reject)$/,'REQUESTS_REVIEW'],
  ['hr','GET',/^\/api\/hr\/payroll(?:\/\d+)?$/,'PAYROLL_READ'],
  ['hr','POST',/^\/api\/hr\/payroll(?:\/preview|\/generate)?$/,'PAYROLL_CREATE'],
  ['hr','POST',/^\/api\/hr\/payroll\/\d+\/(?:approve|pay)$/,'PAYROLL_UPDATE'],
  ['business','POST',/^\/api\/business\/current\/logo$/,'UPDATE'],
  ['inventories','POST',/^\/api\/inventories\/\d+\/images\/upload$/,'UPDATE'],
  ['inventories','POST',/^\/api\/inventories\/\d+\/images\/[^/]+\/primary$/,'UPDATE'],
  ['inventories','DELETE',/^\/api\/inventories\/\d+\/images\/[^/]+$/,'UPDATE'],
  ['sales-documents','POST',/^\/api\/sales-documents\/\d+\/issue$/,'ISSUE'],
  ['sales-documents','POST',/^\/api\/sales-documents\/\d+\/payments$/,'PAYMENT'],
  ['sales-documents','POST',/^\/api\/sales-documents\/\d+\/cancel$/,'CANCEL'],
  ['expenses','POST',/^\/api\/expenses\/\d+\/(?:approve|reject)$/,'APPROVE'],
  ['expenses','POST',/^\/api\/expenses\/\d+\/pay$/,'PAY'],
  ['financial-transactions','POST',/^\/api\/financial-transactions\/\d+\/reverse$/,'REVERSE'],
  ['journal-entries','POST',/^\/api\/journal-entries\/\d+\/post$/,'POST'],
  ['journal-entries','POST',/^\/api\/journal-entries\/\d+\/void$/,'VOID'],
  ['payrolls','POST',/^\/api\/payrolls\/\d+\/approve$/,'APPROVE'],
  ['payrolls','POST',/^\/api\/payrolls\/\d+\/pay$/,'PAY'],
  ['employee-requests','POST',/^\/api\/employee-requests\/\d+\/(?:approve|reject)$/,'REVIEW'],
  ['assets','POST',/^\/api\/assets\/\d+\/depreciate$/,'DEPRECIATE'],
  ['assets','POST',/^\/api\/assets\/\d+\/dispose$/,'DISPOSE'],
  ['tax-payment-records','POST',/^\/api\/tax-payment-records\/\d+\/pay$/,'PAY'],
  ['subscriptions','POST',/^\/api\/subscriptions\/checkout\/[^/]+\/(?:complete|cancel)$/,'UPDATE'],
  ['subscriptions','POST',/^\/api\/subscriptions\/\d+\/change-plan(?:\/(?:checkout|free))?$/,'UPDATE'],
  ['subscriptions','POST',/^\/api\/subscriptions\/\d+\/renew\/checkout$/,'UPDATE'],
  ['subscriptions','POST',/^\/api\/subscriptions\/\d+\/resume$/,'UPDATE'],
  ['subscriptions','POST',/^\/api\/subscriptions\/\d+\/retry-payment$/,'UPDATE'],
  ['subscriptions','POST',/^\/api\/subscriptions\/\d+\/cancel$/,'CANCEL'],
  ['loans','POST',/^\/api\/loans\/\d+\/payments$/,'PAY'],
  ['tax-engine','POST',/^\/api\/tax-engine\/(?:seed|updates\/.*)$/,'ADMIN'],
  ['accounting','POST',/^\/api\/accounting\/inbox\/\d+\/confirm$/,'CONFIRM'],
  ['accounting','POST',/^\/api\/accounting\/inbox\/\d+\/reject$/,'REJECT'],
  ['accounting','POST',/^\/api\/accounting\/journal-interpretation$/,'READ'],
];

const CRUD = {GET:'READ',POST:'CREATE',PUT:'UPDATE',PATCH:'UPDATE',DELETE:'DELETE'};

export function apiPath(path=''){
  const value=String(path||'');
  if(value.startsWith('/api/')) return value.split('?')[0];
  if(value.startsWith('/')) return `/api${value.split('?')[0]}`;
  return `/api/${value.split('?')[0]}`;
}

export function resolvePermission(path, method='GET'){
  const fullPath=apiPath(path);
  const verb=String(method||'GET').toUpperCase();
  const parts=fullPath.split('/').filter(Boolean);
  const module=parts[0]==='api' ? parts[1] : null;
  if(!module) return null;
  for(const [m,v,pattern,action] of ACTION_OVERRIDES){
    if(module===m && verb===v && pattern.test(fullPath)) return `${module.replaceAll('-','_').toUpperCase()}_${action}`;
  }
  const action=CRUD[verb];
  return action ? `${module.replaceAll('-','_').toUpperCase()}_${action}` : null;
}
