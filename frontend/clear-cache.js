// 在浏览器控制台执行此代码以清除所有缓存并重新加载

console.log('🧹 开始清除缓存...');

// 1. 清除localStorage
localStorage.clear();
console.log('✅ localStorage已清除');

// 2. 清除sessionStorage
sessionStorage.clear();
console.log('✅ sessionStorage已清除');

// 3. 清除Service Worker缓存
if ('caches' in window) {
    caches.keys().then(names => {
        names.forEach(name => {
            caches.delete(name);
            console.log(`✅ 缓存 ${name} 已删除`);
        });
    });
}

// 4. 强制重新加载页面（忽略所有缓存）
setTimeout(() => {
    console.log('🔄 正在强制重新加载页面...');
    location.reload(true);
}, 1000);
