from figure_scraper.website import Website
import figure_scraper.constants as constants
from multiprocessing import Pool
import json
import os


class HobbySearch(Website):
    base_folder = constants.FOLDER_HOBBYSEARCH
    title = constants.WEBSITE_TITLE_HOBBYSEARCH
    keywords = ['https://www.1999.co.jp/']

    page_prefix = 'https://www.1999.co.jp'
    product_url_template = 'https://www.1999.co.jp/%s'

    @classmethod
    def run(cls):
        cls.init()
        while True:
            print('[INFO] %s Scraper' % cls.title)
            print('[INFO] Product Page URL is in the format: https://www.1999.co.jp/{product_id}')
            expr = input('Enter expression (Product IDs): ').strip()
            if len(expr) == 0:
                return
            evaluate = True
            use_jan = False
            is_scan = False
            while True:
                print('Select name of file to save as: ')
                print('1: Use Product ID as name')
                print('2: Use JAN code as name if possible')
                print('3: Scan for JAN code instead of downloading images')
                print('0: Return')

                try:
                    choice = int(input('Enter choice: ').strip())
                    if choice == 1:
                        break
                    elif choice == 2:
                        use_jan = True
                        break
                    elif choice == 3:
                        is_scan = True
                        break
                    elif choice == 0:
                        evaluate = False
                        break
                    else:
                        raise Exception
                except:
                    print('[ERROR] Invalid choice.')
            if evaluate:
                numbers = cls.get_sorted_page_numbers(expr)
                today = cls.get_today_date()
                if is_scan:
                    scan_output_file = constants.FILE_HOBBYSEARCH_SCAN_OUTPUT % today
                    print('The result of the scan is saved at: %s' % scan_output_file)
                    temp_folder = cls.base_folder + '/' + constants.SUBFOLDER_HOBBYSEARCH_TEMP
                    if not os.path.exists(temp_folder):
                        os.makedirs(temp_folder)
                    if len(numbers) == 1:
                        cls.scan_product_page(numbers[0])
                    else:
                        max_processes = min(cls.max_processes, len(numbers))
                        if max_processes <= 0:
                            max_processes = 1
                        with Pool(max_processes) as p:
                            results = []
                            for number in numbers:
                                result = p.apply_async(cls.scan_product_page, (number,))
                                results.append(result)
                            for result in results:
                                result.wait()

                    item_list = []
                    for number in numbers:
                        filepath = temp_folder + '/' + str(number)
                        if os.path.exists(filepath):
                            if os.path.exists(filepath):
                                with open(filepath, 'r', encoding='utf-8') as f:
                                    line = f.readline()
                                    split1 = line.replace('\n', '').split('\t')
                                    if len(split1) == 3:
                                        item_list.append({'id': split1[0], 'jan': split1[1], 'title': split1[2]})
                    with open(scan_output_file, 'a+', encoding='utf-8') as f:
                        for item in item_list:
                            f.write('%s\t%s\t%s\n' % (item['id'], item['jan'], item['title']))
                    for number in numbers:
                        filepath = temp_folder + '/' + str(number)
                        if os.path.exists(filepath):
                            os.remove(filepath)
                    if os.path.exists(temp_folder):
                        os.removedirs(temp_folder)
                    continue

                download_one_str = input('Download one image only (y/n)? ')
                download_one = download_one_str.strip().lower() == 'y'

                print('[INFO] Images will be saved at %s' % (cls.base_folder + '/' + today))
                if len(numbers) == 1:
                    cls.process_product_page(numbers[0], use_jan, today, download_one)
                elif len(numbers) > 1:
                    max_processes = min(cls.max_processes, len(numbers))
                    if max_processes <= 0:
                        max_processes = 1
                    with Pool(max_processes) as p:
                        results = []
                        for number in numbers:
                            result = p.apply_async(cls.process_product_page, (number, use_jan, today, download_one))
                            results.append(result)
                        for result in results:
                            result.wait()

    @classmethod
    def process_product_page(cls, product_id, use_jan=False, folder=None, download_one=False):
        id_ = str(product_id)
        product_url = cls.product_url_template % id_
        image_name_prefix = id_

        try:
            headers = constants.HTTP_HEADER_USER_AGENT
            headers['cache-control'] = 'no-cache'
            headers['pragma'] = 'no-cache'
            soup = cls.get_soup(product_url, impersonate=True, headers=headers)
            script_tag = soup.select('script[type="application/ld+json"]')
            if len(script_tag) == 0:
                return
            json_obj = json.loads(script_tag[0].string)

            image_urls = []
            jan_code = ''
            for obj in json_obj:
                if 'gtin13' in obj:
                    jan_code = obj['gtin13']
                if 'image' in obj and len(obj['image']) > 0:
                    image_urls.append(obj['image'])
                else:
                    continue
                break

            if use_jan and len(jan_code) > 0:
                image_name_prefix = jan_code

            images = soup.select('.c-product-detail__carousel-splide-slide-img img[src]')
            for image in images:
                if len(image['src']) > 0 and image['src'] not in image_urls:
                    image_urls.append(image['src'])

            if len(image_urls) == 0:
                print('[ERROR] Product ID %s does not exists.' % id_)
                return

            if download_one:
                image_urls = image_urls[0:1]

            _zfill = len(str(len(image_urls)))
            for i in range(len(image_urls)):
                try:
                    image_ext = image_urls[i].split('?')[0].split('.')[-1]
                except:
                    image_ext = 'jpg'
                if len(image_urls) == 1:
                    image_name = image_name_prefix
                else:
                    image_name = image_name_prefix + '_' + str(i + 1).zfill(_zfill)
                if folder:
                    image_name = folder + '/' + image_name
                cls.download_image(cls.page_prefix + image_urls[i], image_name + '.' + image_ext)
        except Exception as e:
            print('[ERROR] Error in processing %s' % product_url)
            print(e)

    @classmethod
    def scan_product_page(cls, product_id):
        id_ = str(product_id)
        product_url = cls.product_url_template % id_
        if not os.path.exists(constants.SUBFOLDER_HOBBYSEARCH_SCAN):
            os.makedirs(constants.SUBFOLDER_HOBBYSEARCH_SCAN)
        try:
            headers = constants.HTTP_HEADER_USER_AGENT
            headers['cache-control'] = 'no-cache'
            headers['pragma'] = 'no-cache'
            soup = cls.get_soup(product_url, impersonate=True, headers=headers)
            script_tag = soup.select('script[type="application/ld+json"]')
            if len(script_tag) == 0:
                return
            json_obj = json.loads(script_tag[0].string)
            name = None
            jan = None
            for obj in json_obj:
                if 'name' in obj:
                    name = obj['name']
                if 'gtin13' in obj:
                    jan = obj['gtin13']
                if name is None or jan is None:
                    continue
                break
            if name is None or jan is None:
                print('[ERROR] Product ID %s does not exists.' % str(product_id))
                return
            filepath = cls.base_folder + '/' + constants.SUBFOLDER_HOBBYSEARCH_TEMP + '/' + str(product_id)
            with open(filepath, 'a+', encoding='utf-8') as f:
                f.write('%s\t%s\t%s' % (str(product_id), jan, name))
            print('Processed %s' % product_url)
        except Exception as e:
            print('[ERROR] Error in processing %s' % product_url)
            print(e)
