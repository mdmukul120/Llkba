<?php
/**
 * ============================================================
 *  promo_toggle.php  —  Promo ON/OFF toggle endpoint
 * ============================================================
 *  আগের promo_toggle.php এর compatible replacement:
 *    - সিক্রেট যাচাই করে (k বা secret প্যারামিটার)
 *    - switch_app.json-এর promo_on ফ্ল্যাগ ON/OFF করে
 *      (ফাইলের অন্য সব key অপরিবর্তিত থাকে)
 *    - JSON রিটার্ন করে: { ok, promo_on, updated_at }
 *
 *  অনুরোধের উদাহরণ:
 *    GET promo_toggle.php?k=YOUR_SECRET&action=status
 *    GET promo_toggle.php?k=YOUR_SECRET&action=toggle
 *    GET promo_toggle.php?k=YOUR_SECRET&action=on
 *    GET promo_toggle.php?k=YOUR_SECRET&action=off
 *
 *  নোট: promo_admin.html পেজ ওপেন হলে promo_open_log.php-তে
 *        আলাদাভাবে লগ হয় — toggle এর সাথে কাউন্ট জড়ানো নয়,
 *        যাতে শুধু স্ট্যাটাস দেখলেও ভুল কাউন্ট না বাড়ে।
 * ============================================================
 */
declare(strict_types=1);

date_default_timezone_set('Asia/Dhaka');

header('Content-Type: application/json; charset=utf-8');
header('Cache-Control: no-store, no-cache, must-revalidate');

/* ------------------------------------------------------------
 * এখানে তোমার Promo Admin সিক্রেটটি বসাও।
 * খালি রাখলে config.php থেকে নেওয়া হবে।
 * ---------------------------------------------------------- */
define('PROMO_TOGGLE_SECRET', '');

/* ================= সিক্রেট যাচাই ================= */

$expectedSecret = '';

if (PROMO_TOGGLE_SECRET !== '') {
    $expectedSecret = PROMO_TOGGLE_SECRET;
} elseif (($envSecret = ($_SERVER['PROMO_SECRET'] ?? $_ENV['PROMO_SECRET'] ?? getenv('PROMO_SECRET'))) && is_string($envSecret) && $envSecret !== '') {
    $expectedSecret = $envSecret; // Vercel / server environment variable
} else {
    $configFile = __DIR__ . '/config.php';
    if (is_file($configFile)) {
        require_once $configFile;
        foreach (['PROMO_SECRET', 'PROMO_ADMIN_SECRET', 'ADMIN_SECRET', 'PANEL_SECRET', 'SECRET_KEY', 'SECRET'] as $constName) {
            if (defined($constName) && is_string(constant($constName)) && constant($constName) !== '') {
                $expectedSecret = constant($constName);
                break;
            }
        }
    }
}

function respond_json(bool $ok, array $payload, int $status = 200): void
{
    http_response_code($status);
    echo json_encode(array_merge(['ok' => $ok], $payload), JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE);
    exit;
}

if ($expectedSecret === '') {
    respond_json(false, [
        'error' => 'Server-এ সিক্রেট সেট করা হয়নি। promo_toggle.php-তে PROMO_TOGGLE_SECRET বসাও, অথবা config.php-তে সিক্রেট কনস্ট্যান্ট রাখো।',
    ], 500);
}

$providedSecret = (string) (
    $_GET['k']
    ?? $_POST['k']
    ?? $_GET['secret']
    ?? $_POST['secret']
    ?? $_SERVER['HTTP_X_PROMO_SECRET']
    ?? ''
);

if ($providedSecret === '') {
    respond_json(false, ['error' => 'Secret missing'], 400);
}

if (!hash_equals($expectedSecret, $providedSecret)) {
    respond_json(false, ['error' => 'Wrong secret'], 401);
}

/* ================= switch_app.json আপডেট ================= */

$switchFile = __DIR__ . '/switch_app.json';
$fp = @fopen($switchFile, 'c+');
if ($fp === false) {
    respond_json(false, ['error' => 'switch_app.json তৈরি/খোলা যায়নি।'], 500);
}
flock($fp, LOCK_EX);

try {
    rewind($fp);
    $raw = stream_get_contents($fp);
    $data = ($raw !== false && trim($raw) !== '') ? json_decode($raw, true) : null;
    if (!is_array($data)) {
        $data = [];
    }

    $action = (string) ($_GET['action'] ?? $_POST['action'] ?? 'status');
    $current = (bool) ($data['promo_on'] ?? false);

    if ($action === 'toggle') {
        $data['promo_on'] = !$current;
    } elseif ($action === 'on') {
        $data['promo_on'] = true;
    } elseif ($action === 'off') {
        $data['promo_on'] = false;
    }
    // action=status হলে কিছুই বদলায় না, শুধু বর্তমান অবস্থা রিটার্ন করে

    if ($action !== 'status') {
        $data['promo_updated_at'] = date('c');
        rewind($fp);
        ftruncate($fp, 0);
        fwrite($fp, json_encode($data, JSON_PRETTY_PRINT | JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE));
        fflush($fp);
    }

    respond_json(true, [
        'promo_on'   => (bool) ($data['promo_on'] ?? false),
        'updated_at' => $data['promo_updated_at'] ?? null,
    ]);
} finally {
    flock($fp, LOCK_UN);
    fclose($fp);
}
