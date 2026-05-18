class AuthManager {
    constructor() {
        this.apiUrl = 'http://localhost:5000/api';
        this.storageKey = 'smart_energy_user';
    }

    async register(name, email, password, phone = '') {
        try {
            const response = await fetch(`${this.apiUrl}/register`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ name, email, password, phone })
            });
            const result = await response.json();
            
            if (result.success) {
                // Store in localStorage for demo
                const users = JSON.parse(localStorage.getItem('users') || '[]');
                const newUser = {
                    id: users.length + 1,
                    name: name,
                    email: email,
                    password: btoa(password),
                    phone: phone,
                    created_at: new Date().toISOString()
                };
                users.push(newUser);
                localStorage.setItem('users', JSON.stringify(users));
            }
            return result;
        } catch (error) {
            console.error('Registration error:', error);
            return { success: false, message: 'Network error' };
        }
    }

    async login(email, password, remember = false) {
        try {
            const response = await fetch(`${this.apiUrl}/login`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ email, password })
            });
            const result = await response.json();
            
            if (result.success) {
                const user = result.user;
                if (remember) {
                    localStorage.setItem(this.storageKey, JSON.stringify(user));
                } else {
                    sessionStorage.setItem(this.storageKey, JSON.stringify(user));
                }
            }
            return result;
        } catch (error) {
            console.error('Login error:', error);
            // Fallback to localStorage for demo
            const users = JSON.parse(localStorage.getItem('users') || '[]');
            const user = users.find(u => u.email === email && atob(u.password) === password);
            if (user) {
                const sessionUser = { id: user.id, name: user.name, email: user.email };
                if (remember) {
                    localStorage.setItem(this.storageKey, JSON.stringify(sessionUser));
                } else {
                    sessionStorage.setItem(this.storageKey, JSON.stringify(sessionUser));
                }
                return { success: true, user: sessionUser };
            }
            return { success: false, message: 'Invalid credentials!' };
        }
    }

    logout() {
        localStorage.removeItem(this.storageKey);
        sessionStorage.removeItem(this.storageKey);
        window.location.href = 'login.html';
    }

    getCurrentUser() {
        let user = localStorage.getItem(this.storageKey);
        if (!user) user = sessionStorage.getItem(this.storageKey);
        return user ? JSON.parse(user) : null;
    }

    isLoggedIn() {
        return this.getCurrentUser() !== null;
    }

    requireAuth() {
        if (!this.isLoggedIn()) {
            window.location.href = 'login.html';
            return false;
        }
        return true;
    }

    getUserName() {
        const user = this.getCurrentUser();
        return user ? user.name : 'Guest User';
    }

    getUserId() {
        const user = this.getCurrentUser();
        return user ? user.id : 'guest';
    }
}

const authManager = new AuthManager();