# 🔧 Troubleshooting Guide

## Can't Run `python app.py`

### ✅ **Solution 1: Use the Startup Script**
1. Double-click `start.bat` in the project folder
2. This will automatically start the server

### ✅ **Solution 2: Manual Steps**

#### **Step 1: Check Python Installation**
```bash
python --version
```
✅ Should show: `Python 3.x.x`  
❌ If error: Install Python from https://python.org

#### **Step 2: Navigate to Project Directory**
```bash
cd "c:/Users/sujee/OneDrive/Desktop/victus/bloodcell-analyze/bloodcell-analyze"
```

#### **Step 3: Install Dependencies**
```bash
pip install -r requirements.txt
```

#### **Step 4: Run the App**
```bash
python app.py
```

### 📊 **Expected Output:**
```
 * Serving Flask app 'app'
 * Debug mode: on
WARNING: This is a development server.
 * Running on http://127.0.0.1:5000
 * Running on http://192.168.x.x:5000
Press CTRL+C to quit
```

### 🌐 **Access the App:**
Open your browser and go to:
- http://127.0.0.1:5000
- http://localhost:5000

---

## Common Errors & Fixes

### ❌ **Error: "ModuleNotFoundError"**
**Solution:**
```bash
pip install flask werkzeug pillow opencv-python scikit-learn matplotlib joblib reportlab
```

### ❌ **Error: "Port 5000 is already in use"**
**Solution 1:** Kill the existing process
```bash
# Windows
netstat -ano | findstr :5000
taskkill /PID <PID_NUMBER> /F
```

**Solution 2:** Use a different port
Edit `app.py` line 483:
```python
app.run(host="0.0.0.0", port=5001, debug=True)  # Changed to 5001
```

### ❌ **Error: "sqlite3.OperationalError"**
**Solution:** Delete the database and restart
```bash
del data.db
python app.py
```

### ❌ **Error: "Permission Denied"**
**Solution:** Run as Administrator
1. Right-click `start.bat`
2. Select "Run as administrator"

---

## 🚀 **Quick Start Checklist**

- [ ] Python 3.7+ installed
- [ ] All dependencies installed (`pip install -r requirements.txt`)
- [ ] In correct directory
- [ ] Port 5000 is free
- [ ] Run `python app.py` or double-click `start.bat`
- [ ] Open http://127.0.0.1:5000 in browser

---

## 📞 **Still Having Issues?**

1. **Check the terminal output** for specific error messages
2. **Verify Python version**: Must be 3.7 or higher
3. **Check if port is in use**: Try a different port
4. **Reinstall dependencies**: Run `pip install -r requirements.txt --force-reinstall`
5. **Check file paths**: Make sure you're in the correct directory

---

## 💡 **Development Tips**

### **Stop the Server:**
Press `Ctrl + C` in the terminal

### **Restart After Code Changes:**
Flask auto-reloads in debug mode, but sometimes you need to:
1. Press `Ctrl + C`
2. Run `python app.py` again

### **View Logs:**
All errors and logs appear in the terminal where you ran `python app.py`

### **Access from Other Devices:**
1. Find your IP: `ipconfig` (Windows) or `ifconfig` (Mac/Linux)
2. Access from other device: `http://YOUR_IP:5000`

---

## ✅ **App is Running When You See:**
```
 * Running on http://127.0.0.1:5000
```

Then open your browser and navigate to that URL! 🎉
