from django.test import TestCase

# Create your tests here.

if __name__ == '__main__':
    for item in range(4):
        try:
            print(item)
        except Exception as e:
            print(e)
        else:
            print('else try')