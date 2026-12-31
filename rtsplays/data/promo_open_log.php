<?php
/**
 * ============================================================
 *  promo_open_log.php  —  NEW FILE
 *  Promo Admin কখন / কতবার সিক্রেট দিয়ে ওপেন হলো তা গণনা করে
 * ============================================================
 *  কাজ:
 *    - সঠিক সিক্রেট নিয়ে আসলে (action=log)  -> নতুন ফাইলে
 *      সিক্রেট + সময় (কখন ওপেন হলো) সেভ হয় এবং কাউন্ট বাড়ে।
 *    - সঠিক সিক্রেট নিয়ে আসলে (action=stats) -> মোট ওপেন সংখ্যা,
 *      প্রথম ওপেন, শেষ ওপেন এবং হিস্টোরি রিটার্ন করে।
 *    - ভুল সিক্রেট হলে কিছুই সেভ হয় না (401 Unauthorized)।
 *
 *  ডেটা কোথায় সেভ হয়:
 *    promo_open_log_data.php  (একই ফোল্ডারে, প্রথমবারেই তৈরি হবে)
 *    ফাইলটির প্রথম লাইনে একটি guard আছে, তাই সরাসরি ব্রাউজারে
 *    খুললে 403 আসবে — কেউ ডেটা দেখতে পারবে না।
 *
 *  সিক্রেট কোথা থেকে আসে (অগ্রাধিকার অনুযায়ী):
 *    1) নিচের PROMO_LOG_SECRET কনস্ট্যান্ট (যদি বসানো থাকে)
 *    2) একই ফোল্ডারের config.php-এর PROMO_SECRET / ADMIN_SECRET /
 *       PANEL_SECRET / SECRET_KEY / SECRET কনস্ট্যান্ট
 *    3) কোনোটাই না থাকলে সার্ভিস বন্ধ থাকবে (500) — নিরাপত্তার জন্য।
 *
 *  অনুরোধের উদাহরণ:
 *    GET promo_open_log.php?action=log&secret=YOUR_SECRET
 *    GET promo_open_log.php?action=stats&secret=YOUR_SECRET
 *  secret এর বদলে k প্যারামিটারও চলবে।
 * ============================================================
 */
declare(strict_types=1);

date_default_timezone_set('Asia/Dhaka'); // বাংলাদেশ সময় (UTC+6)

header('Content-Type: application/json; charset=utf-8');
header('X-Content-Type-Options: nosniff');
header('Cache-Control: no-store, no-cache, must-revalidate');

/* ------------------------------------------------------------
 * এখানে তোমার Promo Admin সিক্রেটটি বসাও।
 * খালি রাখলে config.php থেকে নেওয়া হবে।
 * ---------------------------------------------------------- */
define('PROMO_LOG_SECRET', '');

/* ================= সিক্রেট যাচাই ================= */

$expectedSecret = '';

if (PROMO_LOG_SECRET !== '') {
    $expectedSecret = PROMO_LOG_SECRET;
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
        'error' => 'Server-এ সিক্রেট সেট করা হয়নি। promo_open_log.php-তে PROMO_LOG_SECRET বসাও, অথবা config.php-তে সিক্রেট কনস্ট্যান্ট রাখো।',
    ], 500);
}

$providedSecret = (string) (
    $_GET['secret']
    ?? $_POST['secret']
    ?? $_GET['k']
    ?? $_POST['k']
    ?? $_SERVER['HTTP_X_PROMO_SECRET']
    ?? ''
);

if ($providedSecret === '') {
    respond_json(false, ['error' => 'Secret missing'], 400);
}

if (!hash_equals($expectedSecret, $providedSecret)) {
    respond_json(false, ['error' => 'Wrong secret'], 401);
}

/* ================= লগ ফাইল হ্যান্ডলিং ================= */

const LOG_FILE_NAME = 'promo_open_log_data.php';
const LOG_GUARD = "<?php http_response_code(403); exit; ?>\n";

function log_file_path(): string
{
    return __DIR__ . '/' . LOG_FILE_NAME;
}

function read_log_from_handle($fp): array
{
    rewind($fp);
    $raw = stream_get_contents($fp);
    if ($raw === false || trim($raw) === '') {
        return ['total_opens' => 0, 'opens' => []];
    }
    // guard লাইনের পরের অংশই আসল JSON ডেটা
    $newlinePos = strpos($raw, "\n");
    $json = $newlinePos !== false ? substr($raw, $newlinePos + 1) : $raw;
    $data = json_decode(trim($json), true);
    if (!is_array($data) || !isset($data['opens']) || !is_array($data['opens'])) {
        return ['total_opens' => 0, 'opens' => []];
    }
    $data['total_opens'] = count($data['opens']); // কাউন্ট সবসময় রেকর্ড থেকে হিসাব হয়
    return $data;
}

function write_log_to_handle($fp, array $data): void
{
    rewind($fp);
    ftruncate($fp, 0);
    fwrite($fp, LOG_GUARD . json_encode($data, JSON_PRETTY_PRINT | JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE));
    fflush($fp);
}

/** ডেটা ফাইলটা যেন সরাসরি ওয়েব থেকে পড়া না যায়, তার জন্য .htaccess তৈরি রাখা */
function ensure_htaccess(string $dir): void
{
    $htaccess = $dir . '/.htaccess';
    if (!is_file($htaccess)) {
        @file_put_contents(
            $htaccess,
            "<Files \"" . LOG_FILE_NAME . "\">\n    Require all denied\n</Files>\n"
        );
    }
}

$logPath = log_file_path();
$fp = @fopen($logPath, 'c+');
if ($fp === false) {
    respond_json(false, ['error' => 'Log file তৈরি/খোলা যায়নি। সার্ভারে /data/ ফোল্ডার writable আছে কিনা দেখো।'], 500);
}
flock($fp, LOCK_EX); // একসাথে অনেক অনুরোধ এলে কাউন্ট যেন মিস না হয়

try {
    ensure_htaccess(__DIR__);
    $data = read_log_from_handle($fp);
    $action = (string) ($_GET['action'] ?? $_POST['action'] ?? 'log');

    if ($action === 'stats') {
        // শুধু পড়া — কাউন্ট বাড়বে না
        $opens = $data['opens'];
        respond_json(true, [
            'total_opens' => count($opens),
            'first_open'  => $opens[0]['time'] ?? null,
            'last_open'   => isset($opens[count($opens) - 1]) ? $opens[count($opens) - 1]['time'] : null,
            'opens'       => array_slice(array_reverse($opens), 0, 200), // নতুনটা আগে
        ]);
    }

    // action=log (default): এইবারের ওপেন রেকর্ড করো
    $record = [
        'time'       => date('c'), // কখন ওপেন হলো (ISO 8601, Asia/Dhaka)
        'secret'     => $providedSecret, // কোন সিক্রেট দিয়ে ওপেন হলো
        'ip'         => (string) ($_SERVER['REMOTE_ADDR'] ?? ''),
        'user_agent' => (string) ($_SERVER['HTTP_USER_AGENT'] ?? ''),
    ];
    $data['opens'][] = $record;
    $data['total_opens'] = count($data['opens']);
    write_log_to_handle($fp, $data);

    respond_json(true, [
        'total_opens' => $data['total_opens'],
        'last_open'   => $record['time'],
    ]);
} finally {
    flock($fp, LOCK_UN);
    fclose($fp);
}
