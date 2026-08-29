import {apiFetch,getToken,setToken} from './security/apiFetch.js';
export {getToken,setToken};
export async function api(path,options={}){return apiFetch(path,options);}
export const money=(v,currency='LKR')=>new Intl.NumberFormat('en-LK',{style:'currency',currency,maximumFractionDigits:2}).format(Number(v||0));
export const dateTime=v=>v?new Date(v).toLocaleString():'—';
export const dateOnly=v=>v?new Date(`${v}T00:00:00`).toLocaleDateString():'—';
